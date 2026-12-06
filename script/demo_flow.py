#!/usr/bin/env python3
"""End-to-end InvoicePayments demo flow.

Modes:
  fork   local anvil fork of Aevum testnet (chain 440050); funds accounts
         by impersonating the tUSD8 masterMinter (fork only, no real chain).
  aevum  real Aevum testnet (chain 44005); requires tQDAY + tUSD8 balances.

Writes evidence-<mode>.json and demo-<mode>.log next to this script's dir.
Keys are read from files and never printed.
"""
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _tool(name, env_name):
    """Locate a Foundry binary: env override, then PATH, then a local install."""
    override = os.environ.get(env_name)
    if override:
        return override
    found = shutil.which(name)
    if found:
        return found
    local = os.path.expanduser(f"~/workspace/tools/foundry/bin/{name}")
    return local if os.path.exists(local) else name


CAST = _tool("cast", "CAST_BIN")
FORGE = _tool("forge", "FORGE_BIN")
TUSD8 = "0x456569838f1d43009A91ebA4263147Afd7233483"
MASTER_MINTER = "0x4d4b7031D35B74215bebe33F6AF6e682Ea99d0b1"
AMOUNT = 2_500_000  # 2.5 tUSD8
REFERENCE = "ORDER-2026-1206-001"

log_lines = []


def log(msg):
    print(msg, flush=True)
    log_lines.append(msg)


def run(cmd, env=None, check=True):
    e = dict(os.environ)
    if env:
        e.update(env)
    p = subprocess.run(cmd, capture_output=True, text=True, env=e, cwd=ROOT)
    if check and p.returncode != 0:
        raise RuntimeError(f"cmd failed: {' '.join(cmd[:3])}...\n{p.stdout}\n{p.stderr}")
    return p.stdout.strip()


def cast_call(rpc, to, sig, *args):
    return run([CAST, "call", to, sig, *args, "--rpc-url", rpc])


def cast_send(rpc, key, to, sig, *args):
    out = run([CAST, "send", to, sig, *args, "--rpc-url", rpc,
               "--private-key", key, "--legacy", "--json"])
    return json.loads(out)


def rpc_call(rpc, method, params):
    out = run([CAST, "rpc", method, *[json.dumps(p) if not isinstance(p, str) else p for p in params],
               "--rpc-url", rpc])
    return json.loads(out) if out.startswith(("{", "[", '"')) else out


def _key_file(env_name, generic_name, sibling_name):
    """Resolve a wallet-file path: env override, then ~/.aevum-keys/<name>,
    then a sibling workspace fallback (local dev layout). The resolved file
    always lives OUTSIDE this repo; keys are never committed."""
    override = os.environ.get(env_name)
    if override:
        return os.path.expanduser(override)
    generic = os.path.expanduser(os.path.join("~/.aevum-keys", generic_name))
    if os.path.exists(generic):
        return generic
    sibling = os.path.normpath(os.path.join(ROOT, "..", "assetrix-work", sibling_name))
    if os.path.exists(sibling):
        return sibling
    return generic


def load_keys():
    # Keys come from the environment or from local wallet files kept OUTSIDE
    # this repo. Set MERCHANT_KEY / PAYER_KEY, or MERCHANT_KEY_FILE /
    # PAYER_KEY_FILE pointing at cast-wallet-style JSON. Never commit keys.
    merchant_key = os.environ.get("MERCHANT_KEY")
    merchant = os.environ.get("MERCHANT_ADDRESS")
    if not merchant_key:
        merchant_file = _key_file("MERCHANT_KEY_FILE", "merchant-wallet.json",
                                  "testnet-wallet.json")
        if not os.path.exists(merchant_file):
            raise RuntimeError(
                "merchant wallet file not found; set MERCHANT_KEY or "
                f"MERCHANT_KEY_FILE (looked at {merchant_file})")
        w = json.load(open(merchant_file))
        merchant_key = w["data"][0]["private_key"]
        merchant = w["data"][0]["address"]
    payer_file = _key_file("PAYER_KEY_FILE", "payer-wallet.json",
                           "aevum-payer-wallet.json")
    payer_key = os.environ.get("PAYER_KEY")
    payer = os.environ.get("PAYER_ADDRESS")
    if payer_key and payer:
        pass
    elif os.path.exists(payer_file):
        pw = json.load(open(payer_file))
        payer_key, payer = pw["private_key"], pw["address"]
    else:
        out = run([CAST, "wallet", "new", "--json"])
        parsed = json.loads(out)
        pw = parsed["data"][0] if isinstance(parsed, dict) else parsed[0]
        payer_key, payer = pw["private_key"], pw["address"]
        os.makedirs(os.path.dirname(payer_file), exist_ok=True)
        json.dump({"address": payer, "private_key": payer_key}, open(payer_file, "w"))
        os.chmod(payer_file, 0o600)
    return merchant, merchant_key, payer, payer_key


def fund_fork(rpc, merchant, payer):
    for addr in (merchant, payer, MASTER_MINTER):
        rpc_call(rpc, "anvil_setBalance", [addr, hex(10**18)])
    rpc_call(rpc, "anvil_impersonateAccount", [MASTER_MINTER])
    run([CAST, "send", TUSD8, "configureMinter(address,uint256)", MASTER_MINTER, "100000000000",
         "--rpc-url", rpc, "--from", MASTER_MINTER, "--unlocked", "--legacy"])
    run([CAST, "send", TUSD8, "mint(address,uint256)", payer, "10000000",
         "--rpc-url", rpc, "--from", MASTER_MINTER, "--unlocked", "--legacy"])
    rpc_call(rpc, "anvil_stopImpersonatingAccount", [MASTER_MINTER])
    log("fork funding: merchant+payer 1 tQDAY each; payer minted 10 tUSD8 (fork-only impersonation)")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "fork"
    rpc = "http://127.0.0.1:8555" if mode == "fork" else "https://rpc-test.qday.info"
    merchant, merchant_key, payer, payer_key = load_keys()
    ev = {"mode": mode, "rpc": rpc, "merchant": merchant, "payer": payer,
          "token": TUSD8, "reference": REFERENCE, "amount_base_units": AMOUNT, "steps": []}

    chain_id = int(cast_call(rpc, TUSD8, "decimals()(uint8)") or 0)  # warm-up call
    ev["chain_id"] = int(run([CAST, "chain-id", "--rpc-url", rpc]))
    log(f"mode={mode} chain_id={ev['chain_id']} merchant={merchant} payer={payer}")

    if mode == "fork":
        fund_fork(rpc, merchant, payer)
    else:
        bal = int(run([CAST, "balance", merchant, "--rpc-url", rpc]))
        tbal = int(cast_call(rpc, TUSD8, "balanceOf(address)(uint256)", payer).split()[0])
        log(f"real testnet balances: merchant tQDAY wei={bal}, payer tUSD8={tbal}")
        if bal == 0 or tbal < AMOUNT:
            raise RuntimeError("insufficient testnet funds; claim the Discord faucet first")

    # 1. deploy
    out = run([FORGE, "script", "script/Deploy.s.sol", "--rpc-url", rpc, "--broadcast",
               "--legacy", "--private-key", merchant_key, "--json"],
              env={"TOKEN": TUSD8})
    # forge --json prints a JSON blob possibly preceded by logs; find contract address in broadcast file
    bfile = os.path.join(ROOT, "broadcast", "Deploy.s.sol", str(ev["chain_id"]), "run-latest.json")
    b = json.load(open(bfile))
    deploy_tx = b["transactions"][0]["hash"]
    contract = b["transactions"][0]["contractAddress"]
    deploy_block = int(b["receipts"][0]["blockNumber"], 16)
    ev["contract"] = contract
    ev["steps"].append({"step": "deploy", "tx": deploy_tx, "block": deploy_block, "contract": contract})
    log(f"1. deployed InvoicePayments at {contract} (tx {deploy_tx}, block {deploy_block})")

    # 2. create invoice
    ref_hash = run([CAST, "keccak", REFERENCE])
    due_at = int(time.time()) + 7 * 86400
    r = cast_send(rpc, merchant_key, contract,
                  "createInvoice(address,uint256,bytes32,uint64)",
                  merchant, str(AMOUNT), ref_hash, str(due_at))
    invoice_id = int(cast_call(rpc, contract, "invoiceCount()(uint256)").split()[0])
    ev["invoice_id"] = invoice_id
    ev["reference_hash"] = ref_hash
    ev["due_at"] = due_at
    ev["steps"].append({"step": "createInvoice", "tx": r["transactionHash"],
                        "block": int(r["blockNumber"], 16), "invoice_id": invoice_id})
    log(f"2. merchant created invoice #{invoice_id}: 2.5 tUSD8, ref {REFERENCE} ({ref_hash[:18]}...), "
        f"due {due_at} (tx {r['transactionHash']})")

    # 3. payer approves
    r = cast_send(rpc, payer_key, TUSD8, "approve(address,uint256)", contract, str(AMOUNT))
    ev["steps"].append({"step": "approve", "tx": r["transactionHash"], "block": int(r["blockNumber"], 16)})
    log(f"3. payer approved InvoicePayments to pull 2.5 tUSD8 (tx {r['transactionHash']})")

    # 4. payer pays
    r = cast_send(rpc, payer_key, contract, "payInvoice(uint256)", str(invoice_id))
    ev["steps"].append({"step": "payInvoice", "tx": r["transactionHash"],
                        "block": int(r["blockNumber"], 16), "logs": r.get("logs", [])})
    log(f"4. payer paid invoice #{invoice_id} in full (tx {r['transactionHash']}, "
        f"block {int(r['blockNumber'], 16)})")

    # 5. verify reads
    receipt = cast_call(rpc, contract,
                        "getReceipt(uint256)((bool,address,address,uint256,bytes32,uint64))",
                        str(invoice_id))
    is_paid = cast_call(rpc, contract, "isPaid(uint256)(bool)", str(invoice_id))
    merchant_bal = cast_call(rpc, TUSD8, "balanceOf(address)(uint256)", merchant)
    payer_bal = cast_call(rpc, TUSD8, "balanceOf(address)(uint256)", payer)
    ev["verify"] = {"getReceipt_raw": receipt, "isPaid": is_paid,
                    "merchant_tusd8": merchant_bal, "payer_tusd8": payer_bal}
    log(f"5. getReceipt -> {receipt}")
    log(f"   isPaid={is_paid} merchant tUSD8={merchant_bal} payer tUSD8={payer_bal}")

    json.dump(ev, open(os.path.join(ROOT, f"evidence-{mode}.json"), "w"), indent=2)
    open(os.path.join(ROOT, f"demo-{mode}.log"), "w").write("\n".join(log_lines) + "\n")
    log(f"evidence written: evidence-{mode}.json")


if __name__ == "__main__":
    main()
