"""CLI: python -m orbitsplit.cli split --total 30 --to G...:2 --to G...:1"""
from __future__ import annotations
import argparse, json, os, sys
from .split import Recipient, make_memo, split_payment, xlm_to_stroops
from .stellar_client import OrbitSplitClient


def _parse_recipients(items: list[str]) -> list[Recipient]:
    out = []
    for item in items:
        parts = item.split(":")
        account = parts[0]
        weight = int(parts[1]) if len(parts) > 1 else 1
        label = parts[2] if len(parts) > 2 else ""
        out.append(Recipient(account, weight, label))
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="orbitsplit")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split", help="preview or submit an atomic split payment")
    s.add_argument("--total", required=True, help="total XLM, e.g. 30.5")
    s.add_argument("--to", action="append", required=True,
                   help="ACCOUNT[:WEIGHT[:LABEL]] (repeatable)")
    s.add_argument("--purpose", default="split")
    s.add_argument("--submit", action="store_true",
                   help="actually submit (needs ORBITSPLIT_SECRET env, testnet)")
    v = sub.add_parser("verify", help="verify a transaction hash on Horizon")
    v.add_argument("hash")
    b = sub.add_parser("balance", help="show XLM balance")
    b.add_argument("account")
    args = p.parse_args(argv)
    client = OrbitSplitClient("testnet")
    if args.cmd == "split":
        shares = split_payment(xlm_to_stroops(args.total), _parse_recipients(args.to))
        print(json.dumps([{"account": s.account, "label": s.label, "xlm": s.xlm}
                          for s in shares], indent=2))
        if args.submit:
            secret = os.environ.get("ORBITSPLIT_SECRET")
            if not secret:
                print("Set ORBITSPLIT_SECRET (testnet key) to submit.", file=sys.stderr)
                return 2
            print(json.dumps(client.submit_split(secret, shares,
                                                 make_memo(args.purpose)), indent=2))
    elif args.cmd == "verify":
        print(json.dumps(client.verify_tx(args.hash), indent=2))
    elif args.cmd == "balance":
        print(client.balance_xlm(args.account))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
