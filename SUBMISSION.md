# DoraHacks submission draft — Stellar Hacks: Full Orbit
Deadline: 29 Dec 2026 20:00 UTC = 30 Dec 2026 03:00 WIB. Pool $10,000 in XLM, top 10 ($400-$3,000). No guarantee.

## Project name
OrbitSplit — atomic split payments + escrow on Stellar

## One-liner
Pay a whole team in one atomic Stellar transaction, and lock freelancer
escrow with Stellar's native claimable balances. No custom contract,
no custodian, no partial payouts.

## Description (paste-ready)
Splitting one payment across contributors usually means N separate
transfers: N fees, N chances to fat-finger an amount, and no guarantee
everyone is paid. OrbitSplit computes exact integer-stroop shares
(weighted, duplicates merged, remainder distributed deterministically,
sum(shares) == total always) and submits them as multiple payment
operations in a single transaction — either everyone is paid or nobody
is. For work-in-progress, funds sit in a claimable balance only the
freelancer can claim before the deadline; after it, the funder can
reclaim. That is Stellar's native escrow primitive.

Built testnet-first: the client defaults to testnet and refuses mainnet
unless explicitly confirmed (covered by tests). Includes a CLI
(preview / submit / verify / balance), a one-command end-to-end testnet
demo (friendbot-funded throwaway accounts: 30 XLM atomic split 2:1:1,
5 XLM escrow, claim, Horizon re-read), a read-only web tracker for
testnet tx hashes, and 13 passing unit tests.

## How to run
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests -q
.venv/bin/python demo.py   # writes PROOF.json with public tx hashes

## Honest status
Unit tests pass (13/13). Testnet proof is real and re-verified on
Horizon (PROOF.json): atomic split 30 XLM 2:1:1 (15 / 7.5 / 7.5),
tx 6480d32fbbe7db239b827a2573ed5e36e9f98f42329eb1d19353954e6a1eb8b4
(ledger 6480746); escrow claimable balance 5 XLM,
tx 8ea1befad8261c985e243b568a74b7a02c989faddc2e7174be0ae87ccbadf3e3
(ledger 6480767); freelancer claim,
tx 56d47fe2509d5c792fab0e4517174f13efac637bdb90035a635b68a763d5429f
(ledger 6480786). All successful=true on Stellar testnet; explorer
links in PROOF.json. No mainnet funds are used; no earnings claimed.

## Remaining before submit
- [x] Testnet PROOF.json with real tx hashes (above)
- [ ] Public GitHub/GitLab repo with this code + README (no secrets:
      demo-secrets.local.json and .venv are gitignored) — Indra step if
      the Muse GitHub App cannot push
- [ ] Submit on DoraHacks with repo link + tx hashes before
      30 Dec 2026 03:00 WIB
- [ ] Only if winning: ID/selfie check + W-8BEN (payee step, 14 days)
