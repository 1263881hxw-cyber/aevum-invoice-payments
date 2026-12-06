# Aevum entry — evidence record

## Network parameters (source: Aevum Starter Kit docs, aevum-starter-kit.vercel.app/docs)

| Item | Value |
| --- | --- |
| Network | QDay Aevum Testnet |
| Chain ID | 44005 |
| RPC | https://rpc-test.qday.info (HTTPS only) |
| Explorer | https://explorer-test.qday.info |
| Gas token | tQDAY (18 decimals, ~1 gwei) |
| EVM | Shanghai; legacy (type-0) transactions |
| tUSD8 | 0x456569838f1d43009A91ebA4263147Afd7233483 — 6 decimals, FiatToken (USDC-style) behind EIP-1967 proxy; implementation 0xD6bE708F41b07b2F4A7B48889b8e16626e317597; masterMinter 0x4d4b7031D35B74215bebe33F6AF6e682Ea99d0b1. Verified on-chain: decimals()=6, symbol()="tUSD8", mint() reverts "FiatToken: caller is not a minter" for non-minters. |
| Faucets | Discord faucet (1 tQDAY + 5 tUSD8, no mainnet check): join https://discord.gg/bYPhjmrSfK → #verify react ✅ → `/faucet` + address. Web faucet faucet.qday.info: 5 tQDAY only, recipient must hold ~0.0001 ETH / 1 USDT / 1 USDC on Ethereum mainnet. |

Challenge: Aevum Builder Challenge #1, Invoice Payments track; prizes $800/$500/$200 USDT;
deadline 2026-12-11 16:00 CST (08:00 UTC); judging 12–14 Dec; winners 15 Dec. Judging counts
activity on Aevum testnet only. Submission needs: public GitHub repo, Aevum integration evidence
(contract addresses + tx hashes), live demo, documentation, demo video; top 5 do a 3–5 min video
call. Explorer contract verification is not available yet — share addresses + exact commit instead.

## Local verification (2026-12-06)

- `forge test`: **18 passed, 0 failed** (incl. 256-run fuzz). Covers create/fields/events,
  sequential ids, zero-payee/zero-amount/past-due reverts, full-amount settlement + receipt event,
  pay-on-behalf, double-pay revert, expiry revert, success exactly at due date,
  insufficient-allowance revert, insufficient-balance revert, unknown-invoice reverts.
- Shanghai bytecode scan: runtime 3,167 bytes; no Cancun opcodes in the code region
  (one 0x4a byte sits inside the CBOR metadata trailer, not code).
- Demo page `web/index.html`: inline keccak256 verified against `cast keccak`
  (ref hash 0xfd14e9ea…ff1f matches; all six selectors match `cast sig`); read path
  (getInvoice/getReceipt decoding) verified live against the fork deployment.

## Fork rehearsal run (chain 440050, fork of Aevum testnet @ block 4,995,293)

Real tUSD8 state; accounts funded by fork-only impersonation of the masterMinter
(no real-chain effect). Full record: `evidence-fork.json`, log `demo-fork.log`.

| Step | Tx | Block |
| --- | --- | --- |
| Deploy InvoicePayments → 0x67bf15bc4fea2bd8b10d9e4e3932b520bbef4d8d | 0xddfbdcc759ad0bedb418e4e3e09f5f1c574497e91bdf9e1e2b1ec61997117ef2 | 4,995,168 |
| createInvoice #1 (2.5 tUSD8, ref ORDER-2026-1206-001) | 0xcaa7b817561a01e76a04f2a11e07ab950ba5bdb5e62e743b7894f4872b9950dc | 4,995,169 |
| approve 2.5 tUSD8 | 0x1e6438530fb002ea8ede89959905f96a153fced3f36aac57550323d1de658989 | 4,995,170 |
| payInvoice #1 | 0xb2bbf187a548622682086e00c6097807d3e946735aa78ab8b625a8722d232539 | 4,995,171 |

Verified reads: `getReceipt(1)` = paid=true, payer 0x957Cd9D990cD76254Cde7872A469A131ceB2467D,
payee 0xE10dceCFBe792d2B797fAd9D7af17C406cB940Cf, amount 2,500,000, refHash 0xfd14e9ea…ff1f;
merchant tUSD8 2.5, payer tUSD8 7.5 (of 10 minted on fork). Demo video `demo.mp4` is rendered
from this run and labeled as the fork rehearsal.

## Live testnet run (chain 44005) — pending faucet refill (status 2026-12-06)

Test wallet 0xE10dceCFBe792d2B797fAd9D7af17C406cB940Cf currently holds 0 tQDAY / 0 tUSD8
(checked 2026-12-06). The web faucet cannot serve it (recipient mainnet-balance check; wallet
holds no mainnet ETH/USDC, and it dispenses tQDAY only). The Discord faucet is the route:
1 tQDAY + 5 tUSD8, no mainnet check.

Faucet attempts so far (2026-12-06, QDay Discord #faucet):

- New Discord account `jarvisstudioai` (created 2026-12-06, email verified, server ✅
  completed): two `/faucet` claims refused — bot: "Your Discord account must be at least
  30 days old to use the faucet."
- Established account `Hick` (hick0324; server ✅ completed, age requirement passed):
  `/faucet` for 0xE10dceCFBe792d2B797fAd9D7af17C406cB940Cf at 17:11 CST refused — bot:
  **"The faucet is temporarily out of funds. The team has been notified."** Other members
  reported the same reply, corroborating an empty faucet rather than an account issue.
- A manual-drip request was posted in #tech-help at 17:14 CST
  (thread 1579063359418929284: "Faucet: new account refused by 30-day rule — manual drip
  request"), quoting the refusal and the 2026-12-11 deadline. Awaiting moderator response.
- A watch checks the wallet balance and the #tech-help thread every 30 minutes; on
  funding it runs the live flow below immediately, and on a faucet refill it retries the
  `Hick` claim (one claim per account/address; 5 tUSD8 covers the payer's 2.5 share via
  transfer).

Once funded, the live run is one command (payer account 0x957Cd9D990cD76254Cde7872A469A131ceB2467D
needs its tUSD8 share: merchant transfers 2.5 tUSD8 to payer first, or claim the faucet to the
payer and tQDAY to the merchant — two claims, or one claim + one transfer):

```bash
python3 script/demo_flow.py aevum   # deploy → create → approve → pay → verify
python3 script/render_video.py aevum  # re-render demo.mp4 with live hashes
```

Then fill the contract address into `web/index.html` (input default) and the README deployment
table, and record the live hashes here. **Until that run completes, the only deployed
instance is the fork rehearsal above (chain 440050) — its address and hashes must not be
read as live testnet deployment evidence.**
