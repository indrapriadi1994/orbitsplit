"""End-to-end testnet demo — one command, no real funds:

    python demo.py

Creates throwaway testnet accounts, funds them via friendbot, then:
  1. Atomic split: 30 XLM split 2:1:1 to three recipients in ONE transaction.
  2. Escrow: 5 XLM locked in a claimable balance for a freelancer.
  3. Claim: the freelancer claims the escrow.
  4. Verify: the split transaction is re-read from Horizon.
Writes public proof (accounts + tx hashes, NO secret keys) to PROOF.json.
Throwaway secret keys are written only to demo-secrets.local.json (gitignored).
"""
import json
from orbitsplit.split import Recipient, make_memo, split_payment, xlm_to_stroops
from orbitsplit.stellar_client import OrbitSplitClient


def main() -> None:
    client = OrbitSplitClient("testnet")
    payer = client.new_keypair()
    recipients = [client.new_keypair() for _ in range(3)]
    freelancer = client.new_keypair()
    print("Funding payer + freelancer via friendbot (testnet)...")
    client.fund_testnet(payer.public_key)
    client.fund_testnet(freelancer.public_key)
    # Recipients need accounts to receive; fund them too (testnet only).
    for r in recipients:
        client.fund_testnet(r.public_key)
    print(f"Payer {payer.public_key} balance {client.balance_xlm(payer.public_key)} XLM")

    shares = split_payment(xlm_to_stroops("30"), [
        Recipient(recipients[0].public_key, 2, "design"),
        Recipient(recipients[1].public_key, 1, "dev"),
        Recipient(recipients[2].public_key, 1, "ops"),
    ])
    print("Split shares:", [(s.label, s.xlm) for s in shares])
    split = client.submit_split(payer.secret, shares, make_memo("payroll", "dec"))
    print("Split tx:", split)

    escrow = client.create_escrow(payer.secret, freelancer.public_key, "5",
                                  claim_window_seconds=3600)
    print("Escrow:", escrow)
    claim = client.claim_escrow(freelancer.secret, escrow["balance_id"])
    print("Claim tx:", claim)

    verified = client.verify_tx(split["hash"])
    print("Verified split from Horizon:", json.dumps(verified, indent=2))

    proof = {"network": "testnet", "payer": payer.public_key,
             "recipients": [{"account": s.account, "label": s.label, "xlm": s.xlm}
                            for s in shares],
             "split_tx": split, "escrow": escrow, "claim_tx": claim,
             "freelancer": freelancer.public_key, "verified": verified}
    with open("PROOF.json", "w") as f:
        json.dump(proof, f, indent=2)
    with open("demo-secrets.local.json", "w") as f:
        json.dump({"payer": payer.secret, "freelancer": freelancer.secret,
                   "recipients": [r.secret for r in recipients]}, f)
    print("Wrote PROOF.json (public) — demo complete.")


if __name__ == "__main__":
    main()
