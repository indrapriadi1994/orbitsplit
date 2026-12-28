import pytest
from orbitsplit.stellar_client import OrbitSplitClient


def test_mainnet_refused_by_default():
    with pytest.raises(PermissionError):
        OrbitSplitClient("mainnet")


def test_unknown_network_refused():
    with pytest.raises(ValueError):
        OrbitSplitClient("futurenet")


def test_testnet_default():
    assert OrbitSplitClient().network == "testnet"


def test_submit_timeout_polls_by_hash(monkeypatch):
    """POST timeout != tx failed: _submit must poll Horizon by hash."""
    from stellar_sdk.exceptions import ConnectionError as SCError
    from orbitsplit.stellar_client import OrbitSplitClient
    c = OrbitSplitClient("testnet")
    class FakeTx:
        def hash(self): return bytes.fromhex("ab" * 32)
    calls = {"n": 0}
    def boom(tx): raise SCError("read timed out")
    class FakeCall:
        def call(self): return {"successful": True, "hash": "ab" * 32, "ledger": 1}
    class FakeTxs:
        def transaction(self, h):
            assert h == "ab" * 32
            return FakeCall()
    monkeypatch.setattr(c.server, "submit_transaction", boom)
    monkeypatch.setattr(c.server, "transactions", lambda: FakeTxs())
    monkeypatch.setattr("orbitsplit.stellar_client.time.sleep", lambda s: None)
    resp = c._submit(FakeTx())
    assert resp["successful"] is True and resp["ledger"] == 1


def test_build_split_tx_timeout_bounds():
    c = OrbitSplitClient("testnet")
    for bad in (0, 29, 86401):
        with pytest.raises(ValueError):
            c.build_split_tx("S" + "A" * 55, [], "m", timeout_seconds=bad)


def test_find_claimable_balance_from_effects(monkeypatch):
    c = OrbitSplitClient("testnet")
    class Call:
        def __init__(self, recs): self.recs = recs
        def call(self): return {"_embedded": {"records": self.recs}}
    class Q:
        def __init__(self, recs): self.recs = recs
        def for_transaction(self, h): return Call(self.recs)
    monkeypatch.setattr(c.server, "operations",
                        lambda: Q([{"type": "create_claimable_balance"}]))
    monkeypatch.setattr(c.server, "effects",
                        lambda: Q([{"type": "claimable_balance_created",
                                    "balance_id": "00000000" + "ab" * 32}]))
    assert c._find_claimable_balance("x") == "00000000" + "ab" * 32
