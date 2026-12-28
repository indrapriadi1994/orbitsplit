import pytest
from orbitsplit.split import (Recipient, make_memo, split_payment,
                              stroops_to_xlm, validate_account, xlm_to_stroops)

A = "G" + "A" * 55
B = "G" + "B" * 55
C = "G" + "C" * 55


def test_xlm_parsing():
    assert xlm_to_stroops("1") == 10_000_000
    assert xlm_to_stroops("0.0000001") == 1
    assert xlm_to_stroops("30.5") == 305_000_000
    for bad in ["", "0", "-1", "1.00000001", "abc", "1.2.3"]:
        with pytest.raises(ValueError):
            xlm_to_stroops(bad)


def test_stroops_formatting_roundtrip():
    for s in ["1", "30.5", "0.0000001", "123.456789"]:
        assert stroops_to_xlm(xlm_to_stroops(s)) == s


def test_equal_split_exact_sum_with_remainder():
    shares = split_payment(100, [Recipient(A), Recipient(B), Recipient(C)])
    assert sum(s.stroops for s in shares) == 100
    assert [s.stroops for s in shares] == [34, 33, 33]


def test_weighted_split():
    shares = split_payment(xlm_to_stroops("30"),
                           [Recipient(A, 2), Recipient(B, 1), Recipient(C, 1)])
    assert [s.xlm for s in shares] == ["15", "7.5", "7.5"]


def test_duplicate_accounts_merged():
    shares = split_payment(xlm_to_stroops("10"), [Recipient(A, 1), Recipient(A, 1), Recipient(B, 2)])
    assert len(shares) == 2
    assert [s.xlm for s in shares] == ["5", "5"]


def test_validation():
    with pytest.raises(ValueError):
        split_payment(0, [Recipient(A)])
    with pytest.raises(ValueError):
        split_payment(100, [])
    with pytest.raises(ValueError):
        split_payment(100, [Recipient("not-an-account")])
    with pytest.raises(ValueError):
        split_payment(100, [Recipient(A, 0)])
    with pytest.raises(ValueError):
        validate_account("S" + "A" * 55)  # secret key must never be a recipient


def test_memo_capped_at_28_bytes():
    assert len(make_memo("a-very-long-purpose-name-here", "ref").encode()) <= 28
    assert make_memo("payroll", "dec") == "OrbitSplit:payroll:dec"
