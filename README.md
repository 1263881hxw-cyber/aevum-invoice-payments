# Invoice Payments on Aevum — tUSD8 settlement with on-chain receipts

A merchant issues an invoice on-chain; the customer settles it in **tUSD8** for the exact amount;
the `PaymentReceipt` event is the permanent receipt both sides can verify. Built for the
**Aevum Builder Challenge #1** (Invoice Payments track) on QDay Aevum Testnet.

## The problem

Small merchants and freelancers invoice in stablecoins but reconcile payments by hand: a transfer
arrives with no reference, the amount is a cent short, or the same invoice gets "paid" twice in two
threads. Off-chain invoicing tools keep the proof of payment in their own database, so neither side
has a neutral, verifiable receipt.

## How it works

1. **Issue** — the merchant calls `createInvoice(payee, amount, referenceHash, dueAt)`. The payment
   reference (order number, remittance info) is stored as a keccak256 hash, so no private data goes
   on-chain. The invoice starts `Open`.
2. **Pay** — the customer approves tUSD8 and calls `payInvoice(id)`. The contract pulls the **exact**
   invoice amount straight to the payee. Partial payment is impossible (the function takes no amount),
   double payment reverts, payment after the due date reverts, and insufficient balance/allowance
   reverts with a dedicated error.
3. **Receipt** — the `PaymentReceipt(invoiceId, payer, amount, referenceHash, paidAt)` event is the
   settlement proof. `getReceipt(id)` mirrors it from storage, so merchant and customer read the same
   state from the same source.

The contract never custodies funds: money moves payer → payee in one `transferFrom`, and state is
written before the pull (checks-effects-interactions), so an invoice can never read `Paid` without
the money having moved.

## Architecture

```
contracts/
  InvoicePayments.sol        invoice lifecycle + receipt log (the whole product)
  interfaces/IERC20.sol      minimal ERC-20 surface used against tUSD8
test/
  InvoicePayments.t.sol      18 tests: lifecycle, every revert path, fuzz
  mocks/MockUSD8.sol         6-decimal FiatToken-style mock for unit tests
script/
  Deploy.s.sol               Foundry deploy (TOKEN env, defaults to tUSD8)
  demo_flow.py               end-to-end driver: deploy → create → approve → pay → verify
  render_video.py            renders demo.mp4 (1920×1080) from an evidence JSON
web/
  index.html                 static demo: read invoices/receipts, create + pay with a wallet
lib/
  forge-std/                 Foundry test utilities v1.7.3, vendored (MIT/Apache-2.0)
```

- **Token:** tUSD8 `0x456569838f1d43009A91ebA4263147Afd7233483` (6 decimals, USDC-style FiatToken
  behind an EIP-1967 proxy) on QDay Aevum Testnet, chain **44005**, RPC `https://rpc-test.qday.info`,
  explorer `https://explorer-test.qday.info`.
- **EVM:** Shanghai (`evm_version = "shanghai"`; bytecode scanned — no Cancun opcodes). Legacy
  (type-0) transactions, per Aevum conventions.
- **Safety properties:** Open → Paid exactly once; full-amount-only settlement; expiry enforced;
  zero payee / zero amount / past due date rejected at creation; unknown ids revert on every read.

## Deployment status (2026-12-06)

| Item | Value |
| --- | --- |
| Network | QDay Aevum Testnet (44005) |
| InvoicePayments (live testnet) | **pending deployment** — see below |
| Fork rehearsal contract | `0x67bf15bc4fea2bd8b10d9e4e3932b520bbef4d8d` — **local fork only (chain 440050), not a live deployment** |
| Evidence | `evidence.md` (status + fork record), `evidence-fork.json`, `demo-fork.log` |

**What is done:** the contract compiles under Shanghai EVM settings; `forge test` passes
**18/18** (incl. 256-run fuzz); and the full flow — deploy → create invoice #1 (2.5 tUSD8,
ref `ORDER-2026-1206-001`) → approve → pay → receipt verified (`paid=true`, merchant
+2.5 tUSD8) — was rehearsed end-to-end on a local fork of Aevum testnet carrying real
tUSD8 state (fork chain 440050). Hashes and readings are in `evidence-fork.json`; the demo
video `demo.mp4` is rendered from that fork run and labeled as such.

**What is pending:** the live testnet deployment. It needs test tokens from the QDay
Discord faucet, which is temporarily out of funds — bot reply on 2026-12-06:
"The faucet is temporarily out of funds. The team has been notified." A manual-drip
request has been posted in the QDay Discord #tech-help channel. The moment the faucet
refills (or a manual drip lands), the live run is two commands
(`python3 script/demo_flow.py aevum`, then `python3 script/render_video.py aevum`);
the live contract address and transaction hashes will be filled into this table,
`web/index.html`, and `evidence.md` right after deployment. Until then, no address in
this repo should be read as a live deployment — the only deployed instance so far is
the fork rehearsal above.

## Run it yourself

Prerequisites: Foundry (`forge`, `cast`, `anvil`), Python 3. forge-std v1.7.3 is vendored
under `lib/`, so `forge test` works offline with no install step.

Keys are read from the environment or from wallet files kept **outside** this repo —
set `MERCHANT_KEY` / `PAYER_KEY`, or `MERCHANT_KEY_FILE` / `PAYER_KEY_FILE` pointing at
cast-wallet-style JSON. Keys are never printed and never committed (see `.gitignore`).

```bash
forge test                      # 18 unit tests, incl. 256-run fuzz

# Rehearse on a local Aevum fork (real tUSD8, free balances):
anvil --fork-url https://rpc-test.qday.info --hardfork shanghai --chain-id 440050 --port 8555
python3 script/demo_flow.py fork

# Deploy to Aevum testnet (needs tQDAY + tUSD8 from the QDay faucet):
forge script script/Deploy.s.sol --rpc-url https://rpc-test.qday.info \
  --broadcast --legacy --private-key $DEPLOYER_KEY
python3 script/demo_flow.py aevum

# Demo page: open web/index.html, paste the contract address, read or pay.
```

## Tests

`forge test` — 18 passed, 0 failed: creation field/event checks, sequential ids, zero-payee /
zero-amount / past-due reverts, full-amount settlement with receipt event, pay-on-behalf,
double-payment revert, expiry revert (and success exactly at the due date), insufficient-allowance
and insufficient-balance reverts, unknown-invoice reverts on pay/read, and a fuzz test proving exact
amounts always settle across amounts and due windows.

## License & credits

MIT. Network parameters and tUSD8 details from the official Aevum Starter Kit docs
(aevum-starter-kit.vercel.app/docs); no starter-kit code is vendored — the contract, tests, demo
page and driver are original to this repo. Foundry's forge-std (test utilities) is used under its
MIT/Apache-2.0 license.
