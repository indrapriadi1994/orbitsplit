# OrbitSplit — atomic split payments + escrow on Stellar

OrbitSplit pays a whole team in **one atomic Stellar transaction** and
locks freelancer escrow with Stellar's native **claimable balances** —
no custom contract, no custodian, no partial payouts.

Built for Stellar Hacks. Testnet-first: the client defaults to testnet
and refuses mainnet unless the caller explicitly confirms it.

## Why

Splitting one payment across contributors usually means N separate
transfers: N fees, N chances to fat-finger an amount, and no guarantee
everyone is paid. OrbitSplit computes exact integer-stroop shares
(weighted, duplicates merged, remainder distributed deterministically,
`sum(shares) == total` always) and submits them as multiple payment
operations in a single transaction — either everyone is paid or nobody
is. For work-in-progress, funds sit in a claimable balance only the
freelancer can claim before the deadline; after it, the funder can
reclaim. That is Stellar's native escrow primitive.

## What's here

| Path | What |
| --- | --- |
| `orbitsplit/split.py` | Pure split logic: stroop-exact weighted splits, amount parsing (max 7 decimals), account/memo validation. No network. |
| `orbitsplit/stellar_client.py` | Horizon integration via stellar-sdk: atomic split submit, claimable-balance escrow create/claim, tx verification. Mainnet refused by default. |
| `orbitsplit/cli.py` | CLI: preview a split, submit on testnet, verify a tx, check a balance. |
| `demo.py` | One-command end-to-end testnet demo (friendbot-funded throwaway accounts). |
| `web/index.html` | Read-only tracker: paste a testnet tx hash, see its payments from Horizon. No keys, no wallet connect. |
| `tests/` | Unit tests for split math/validation and the mainnet guard. |

## Quick start

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests -q          # unit tests, no network
```

Preview a split (no network, no keys):

```bash
.venv/bin/python -m orbitsplit.cli split --total 30 \
  --to G...:2:design --to G...:1:dev --to G...:1:ops
# -> 15 / 7.5 / 7.5 XLM, exact-sum guaranteed
```

End-to-end testnet demo (creates throwaway accounts, funds them via
friendbot, runs an atomic 30 XLM split 2:1:1, locks 5 XLM escrow,
claims it, re-reads the split from Horizon):

```bash
.venv/bin/python demo.py
# writes PROOF.json (public accounts + tx hashes, no secret keys)
```

Verify any testnet transaction:

```bash
.venv/bin/python -m orbitsplit.cli verify <tx-hash>
# or open web/index.html and paste the hash
```

## Safety

- Testnet by default; `OrbitSplitClient("mainnet")` raises unless
  `confirm_mainnet=True` is passed explicitly (covered by tests).
- Secret keys are never logged or written to public proof files;
  demo throwaway secrets go only to `demo-secrets.local.json`
  (gitignored).
- Recipient validation rejects secret-key-shaped (`S...`) accounts.
- Amounts are integer stroops end-to-end — no float dust.

## Status (honest)

- Unit tests: passing (split math, validation, mainnet guard,
  submit-timeout poll-by-hash fallback).
- On-chain testnet proof landed 28 Dec 2026 (`PROOF.json`): atomic
  split 30 XLM 2:1:1 in one tx
  `6480d32fbbe7db239b827a2573ed5e36e9f98f42329eb1d19353954e6a1eb8b4`
  (ledger 6480746), 5 XLM escrow
  `8ea1befad8261c985e243b568a74b7a02c989faddc2e7174be0ae87ccbadf3e3`
  (ledger 6480767), freelancer claim
  `56d47fe2509d5c792fab0e4517174f13efac637bdb90035a635b68a763d5429f`
  (ledger 6480786) — all `successful: true` re-read from Horizon.
  Direct Horizon `POST /transactions` is blocked by the build
  sandbox's egress policy, so the signed XDRs (built by
  `build_split_tx`/`build_escrow_tx`/`build_claim_tx`, no secret in
  the XDR) were submitted via Stellar Lab import on testnet.
- No mainnet funds are used anywhere in this repo.
