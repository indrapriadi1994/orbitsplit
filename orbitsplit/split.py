"""Pure split-payment logic (no network, fully unit-tested).

Amounts are handled in stroops (1 XLM = 10_000_000 stroops) as integers so
a split always sums exactly to the total — no floating-point dust is lost.
"""
from __future__ import annotations
from dataclasses import dataclass

STROOPS_PER_XLM = 10_000_000
MIN_PAYMENT_STROOPS = 1  # Stellar allows 0.0000001 XLM


@dataclass(frozen=True)
class Recipient:
    account: str
    weight: int = 1
    label: str = ""


@dataclass(frozen=True)
class Share:
    account: str
    label: str
    stroops: int

    @property
    def xlm(self) -> str:
        return stroops_to_xlm(self.stroops)


def xlm_to_stroops(amount: str) -> int:
    """Parse a decimal XLM string into stroops. Rejects >7 decimals."""
    if not isinstance(amount, str) or not amount.strip():
        raise ValueError("amount must be a non-empty string")
    s = amount.strip()
    if s.startswith(("-", "+")):
        raise ValueError("amount must be positive")
    whole, dot, frac = s.partition(".")
    if not whole.isdigit() or (dot and not frac.isdigit()):
        raise ValueError(f"invalid amount: {amount!r}")
    if len(frac) > 7:
        raise ValueError("Stellar amounts support at most 7 decimal places")
    stroops = int(whole) * STROOPS_PER_XLM + int((frac + "0000000")[:7] or 0)
    if stroops <= 0:
        raise ValueError("amount must be greater than zero")
    return stroops


def stroops_to_xlm(stroops: int) -> str:
    if stroops < 0:
        raise ValueError("stroops must be >= 0")
    whole, frac = divmod(stroops, STROOPS_PER_XLM)
    return f"{whole}.{frac:07d}".rstrip("0").rstrip(".") or "0"


def validate_account(account: str) -> str:
    """Cheap structural check for a Stellar public key (G... 56 chars).
    Full checksum validation is done by stellar-sdk before signing."""
    if not isinstance(account, str) or len(account) != 56 or not account.startswith("G"):
        raise ValueError(f"invalid Stellar account: {account!r}")
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")
    if any(c not in allowed for c in account):
        raise ValueError(f"invalid Stellar account characters: {account!r}")
    return account


def split_payment(total_stroops: int, recipients: list[Recipient]) -> list[Share]:
    """Weighted split. Remainder stroops go to the earliest recipients so
    sum(shares) == total_stroops exactly. Duplicate accounts are merged."""
    if total_stroops <= 0:
        raise ValueError("total must be greater than zero")
    if not recipients:
        raise ValueError("at least one recipient is required")
    if len(recipients) > 100:
        raise ValueError("Stellar transactions support at most 100 operations")
    merged: dict[str, Recipient] = {}
    order: list[str] = []
    for r in recipients:
        validate_account(r.account)
        if r.weight <= 0:
            raise ValueError("weights must be positive")
        if r.account in merged:
            prev = merged[r.account]
            merged[r.account] = Recipient(r.account, prev.weight + r.weight, prev.label or r.label)
        else:
            merged[r.account] = r
            order.append(r.account)
    total_weight = sum(merged[a].weight for a in order)
    if total_stroops < len(order) * MIN_PAYMENT_STROOPS:
        raise ValueError("total is too small to give every recipient a payment")
    shares, allocated = [], 0
    for a in order:
        r = merged[a]
        amount = total_stroops * r.weight // total_weight
        shares.append([a, r.label, amount])
        allocated += amount
    remainder = total_stroops - allocated
    i = 0
    while remainder > 0:
        shares[i % len(shares)][2] += 1
        remainder -= 1
        i += 1
    result = [Share(a, label, amt) for a, label, amt in shares]
    if any(s.stroops <= 0 for s in result):
        raise ValueError("a recipient share rounded to zero; increase the total or lower weights")
    assert sum(s.stroops for s in result) == total_stroops
    return result


def make_memo(purpose: str, reference: str = "") -> str:
    """Stellar text memos are capped at 28 bytes."""
    memo = f"OrbitSplit:{purpose}" + (f":{reference}" if reference else "")
    if len(memo.encode()) > 28:
        memo = memo.encode()[:28].decode(errors="ignore")
    return memo
