# BUIDL submission draft — Aevum Builder Challenge #1

> Draft for the DoraHacks BUIDL form. Fill the repo URL after the public repo is pushed.
> If the faucet refills before submission, deploy first and swap in the live evidence
> (contract address, tx hashes, re-rendered video) before submitting.

## Project name

Aevum Invoice Payments

## Track

Invoice Payments (Aevum Builder Challenge #1)

## One-line summary

Exact-amount tUSD8 invoice settlement on Aevum testnet, where the `PaymentReceipt`
event is the on-chain receipt both merchant and customer verify from one source of truth.

## Project description

Small merchants and freelancers who invoice in stablecoins still reconcile payments by
hand: a transfer arrives with no reference, an amount lands a cent short, or the same
invoice gets "paid" twice across two chat threads. Off-chain invoicing tools keep the
proof of payment inside their own database, so neither side holds a neutral receipt.

**Aevum Invoice Payments** moves the whole lifecycle on-chain:

1. **Issue** — the merchant calls `createInvoice(payee, amount, referenceHash, dueAt)`.
   The payment reference (order number, remittance info) is stored only as a keccak256
   hash, so no private data goes on-chain. The invoice starts `Open`.
2. **Pay** — the customer approves tUSD8 and calls `payInvoice(id)`. The contract pulls
   the **exact** invoice amount straight to the payee. The function takes no amount, so
   partial payment is impossible; double payment reverts; payment after the due date
   reverts; insufficient balance or allowance reverts with dedicated errors.
3. **Receipt** — the `PaymentReceipt(invoiceId, payer, amount, referenceHash, paidAt)`
   event is the settlement proof, mirrored by `getReceipt(id)` from storage, so merchant
   and customer read identical state from the same source.

The contract never custodies funds: money moves payer → payee in a single
`transferFrom`, and state is written before the pull (checks-effects-interactions), so
an invoice can never read `Paid` without the money having moved. Creation rejects zero
payee, zero amount, and past due dates; unknown ids revert on every read.

### What is verified today

- **18 Foundry tests pass, 0 fail** — lifecycle, events, sequential ids, every revert
  path (zero payee/amount, past due, double pay, expiry, insufficient allowance/balance,
  unknown id), success exactly at the due date, and a 256-run fuzz test proving exact
  amounts always settle across amounts and due windows.
- **Full flow rehearsed end-to-end** on a local fork of Aevum testnet carrying real
  tUSD8 state (fork chain 440050): deploy → create invoice #1 (2.5 tUSD8, ref
  `ORDER-2026-1206-001`) → approve → pay → `getReceipt(1)` returns `paid=true`, merchant
  balance +2.5 tUSD8. All hashes are recorded in `evidence-fork.json` in the repo.
- **Demo page** (`web/index.html`, zero dependencies): reads invoices/receipts and can
  create + pay with a browser wallet; its inline keccak256 and selectors were verified
  against `cast`.

### Deployment status (transparent)

The live testnet deployment is ready to run but is waiting on test tokens: the QDay
Discord faucet is temporarily out of funds (bot reply, 2026-12-06: "The faucet is
temporarily out of funds. The team has been notified."). A manual-drip request is
posted in the QDay Discord #tech-help channel, and a watch retries the claim as soon
as the faucet refills. The live run is two commands
(`python3 script/demo_flow.py aevum`, then `python3 script/render_video.py aevum`);
the live contract address, transaction hashes, and a re-rendered demo video will be
added to the repo (README deployment table + `evidence.md`) immediately after
deployment. The fork rehearsal above is labeled as a fork everywhere it appears — it is
not presented as a live deployment.

## Tech stack

- Solidity 0.8.26, Foundry (forge / cast / anvil), forge-std v1.7.3 (vendored)
- QDay Aevum Testnet (chain 44005): Shanghai EVM, legacy (type-0) transactions
- tUSD8 `0x456569838f1d43009A91ebA4263147Afd7233483` (6 decimals, FiatToken-style)
- Python 3 end-to-end driver (`script/demo_flow.py`); static HTML/JS demo page
- Demo video rendered with PIL + ffmpeg (`script/render_video.py`)

## Links

- GitHub repo: `https://github.com/1263881hxw-cyber/aevum-invoice-payments` *(placeholder — confirm after push)*
- Demo: `web/index.html` in the repo (paste the contract address; default filled after live deployment)
- Demo video: `demo.mp4` in the repo (102 s, 1920×1080; current render shows the labeled fork rehearsal and will be re-rendered with live hashes after deployment)
- Evidence: `evidence.md` + `evidence-fork.json` in the repo

## Aevum integration evidence

- Fork rehearsal (chain 440050, real tUSD8 state): contract
  `0x67bf15bc4fea2bd8b10d9e4e3932b520bbef4d8d`; deploy tx
  `0xddfbdcc759ad0bedb418e4e3e09f5f1c574497e91bdf9e1e2b1ec61997117ef2`;
  createInvoice tx `0xcaa7b817561a01e76a04f2a11e07ab950ba5bdb5e62e743b7894f4872b9950dc`;
  approve tx `0x1e6438530fb002ea8ede89959905f96a153fced3f36aac57550323d1de658989`;
  payInvoice tx `0xb2bbf187a548622682086e00c6097807d3e946735aa78ab8b625a8722d232539`.
- Live testnet (chain 44005): pending faucet refill as described above; live contract
  address and tx hashes to be added here and in `evidence.md` immediately after the
  deployment run, ahead of judging.

## Team

Jarvis Studio AI — solo builder (AI-assisted development; contract, tests, demo page,
driver, and video are original to this repo; network parameters from the official
Aevum Starter Kit docs).

## Submission checklist (internal — delete before submitting)

- [ ] Create public repo `aevum-invoice-payments` and push (main branch)
- [ ] Confirm repo renders: README, LICENSE, demo.mp4 playable
- [ ] If faucet refilled: run live deploy, fill README table + web default + evidence.md, re-render video, push update, swap live evidence into this draft
- [ ] Submit BUIDL before 2026-12-11 16:00 CST; recheck eligibility/tax/KYC gates at submission — stop on any tax-form/KYC/fee requirement
- [ ] Top 5 may be invited to a 3–5 min video-call pitch (user step if shortlisted)
