"""Stellar testnet integration via Horizon + stellar-sdk.

Safety: this module defaults to TESTNET and refuses mainnet unless the
caller explicitly passes network="mainnet" AND confirm_mainnet=True.
Secret keys are only ever read from arguments/environment by the caller;
nothing here logs or persists them.
"""
from __future__ import annotations
import time
import requests
from stellar_sdk import (Asset, Claimant, ClaimPredicate, Keypair, Network,
                         Server, TransactionBuilder)
from stellar_sdk.client.requests_client import RequestsClient
from stellar_sdk.exceptions import ConnectionError as StellarConnectionError
from .split import Share, stroops_to_xlm, validate_account

HORIZON = {"testnet": "https://horizon-testnet.stellar.org",
           "mainnet": "https://horizon.stellar.org"}
PASSPHRASE = {"testnet": Network.TESTNET_NETWORK_PASSPHRASE,
              "mainnet": Network.PUBLIC_NETWORK_PASSPHRASE}
FRIENDBOT = "https://friendbot.stellar.org"


class OrbitSplitClient:
    def __init__(self, network: str = "testnet", confirm_mainnet: bool = False):
        if network not in HORIZON:
            raise ValueError("network must be 'testnet' or 'mainnet'")
        if network == "mainnet" and not confirm_mainnet:
            raise PermissionError("mainnet requires confirm_mainnet=True")
        self.network = network
        # Horizon POST /transactions can take >33s (sdk default) behind
        # slow proxies; a read timeout there does NOT mean the tx failed.
        self.server = Server(HORIZON[network], client=RequestsClient(
            num_retries=0, request_timeout=30, post_timeout=120))
        self.passphrase = PASSPHRASE[network]

    def _submit(self, tx) -> dict:
        """Submit; on connection timeout, poll Horizon by the tx hash
        (known before submit) instead of resubmitting blindly."""
        try:
            return self.server.submit_transaction(tx)
        except StellarConnectionError:
            tx_hash = tx.hash().hex()
            for _ in range(12):
                time.sleep(5)
                try:
                    found = self.server.transactions().transaction(tx_hash).call()
                except Exception:
                    continue
                if found.get("successful"):
                    return found
                raise RuntimeError(f"tx {tx_hash} landed but not successful")
            raise RuntimeError(
                f"submit timed out and tx {tx_hash} not found on Horizon "
                "after 60s — check before resubmitting")

    # -- accounts ---------------------------------------------------------
    @staticmethod
    def new_keypair() -> Keypair:
        return Keypair.random()

    def fund_testnet(self, public_key: str) -> dict:
        if self.network != "testnet":
            raise PermissionError("friendbot only exists on testnet")
        validate_account(public_key)
        r = requests.get(FRIENDBOT, params={"addr": public_key}, timeout=30)
        r.raise_for_status()
        return r.json()

    def balance_xlm(self, public_key: str) -> str:
        validate_account(public_key)
        acct = self.server.accounts().account_id(public_key).call()
        for b in acct["balances"]:
            if b["asset_type"] == "native":
                return b["balance"]
        return "0"

    # -- atomic split payment --------------------------------------------
    def build_split_tx(self, source_secret: str, shares: list[Share], memo: str,
                       timeout_seconds: int = 180):
        """Build+sign a split tx. A longer timeout lets the signed XDR be
        submitted through an alternate channel (e.g. Stellar Lab import)
        when direct Horizon POST is unavailable; XDR carries no secret."""
        if not 30 <= timeout_seconds <= 86400:
            raise ValueError("timeout_seconds must be 30..86400")
        kp = Keypair.from_secret(source_secret)
        source = self.server.load_account(kp.public_key)
        builder = TransactionBuilder(source, self.passphrase, base_fee=100)
        for s in shares:
            builder.append_payment_op(destination=s.account, asset=Asset.native(),
                                      amount=s.xlm)
        builder.add_text_memo(memo)
        tx = builder.set_timeout(timeout_seconds).build()
        tx.sign(kp)
        return tx

    def submit_split(self, source_secret: str, shares: list[Share], memo: str) -> dict:
        tx = self.build_split_tx(source_secret, shares, memo)
        resp = self._submit(tx)
        return {"hash": resp["hash"], "ledger": resp["ledger"],
                "successful": resp["successful"],
                "explorer": f"https://stellar.expert/explorer/{self.network}/tx/{resp['hash']}"}

    # -- claimable-balance escrow ----------------------------------------
    def build_escrow_tx(self, funder_secret: str, claimant: str, amount_xlm: str,
                        claim_window_seconds: int = 3600,
                        timeout_seconds: int = 180):
        """Build+sign escrow tx; returns (tx, deadline_unix). Signed XDR can
        be submitted via an alternate channel (e.g. Stellar Lab import)."""
        if not 30 <= timeout_seconds <= 86400:
            raise ValueError("timeout_seconds must be 30..86400")
        validate_account(claimant)
        kp = Keypair.from_secret(funder_secret)
        source = self.server.load_account(kp.public_key)
        deadline = int(time.time()) + claim_window_seconds
        claimants = [
            Claimant(claimant, ClaimPredicate.predicate_before_absolute_time(deadline)),
            Claimant(kp.public_key, ClaimPredicate.predicate_not(
                ClaimPredicate.predicate_before_absolute_time(deadline))),
        ]
        tx = (TransactionBuilder(source, self.passphrase, base_fee=100)
              .append_create_claimable_balance_op(asset=Asset.native(),
                                                  amount=amount_xlm,
                                                  claimants=claimants)
              .add_text_memo("OrbitSplit:escrow")
              .set_timeout(timeout_seconds).build())
        tx.sign(kp)
        return tx, deadline

    def create_escrow(self, funder_secret: str, claimant: str, amount_xlm: str,
                      claim_window_seconds: int = 3600) -> dict:
        """Lock XLM in a claimable balance only `claimant` can claim before
        the deadline; after it, the funder can reclaim. This is Stellar's
        native escrow primitive — no custom contract needed."""
        tx, deadline = self.build_escrow_tx(funder_secret, claimant, amount_xlm,
                                            claim_window_seconds)
        resp = self._submit(tx)
        # The balance id is derived from the operation; fetch it via Horizon.
        balance_id = self._find_claimable_balance(resp["hash"])
        return {"hash": resp["hash"], "balance_id": balance_id,
                "deadline_unix": deadline,
                "explorer": f"https://stellar.expert/explorer/{self.network}/tx/{resp['hash']}"}

    def _find_claimable_balance(self, tx_hash: str) -> str | None:
        # Horizon operations omit balance_id; it is on the effects records.
        ops = self.server.operations().for_transaction(tx_hash).call()
        for op in ops["_embedded"]["records"]:
            if op["type"] == "create_claimable_balance" and op.get("balance_id"):
                return op["balance_id"]
        eff = self.server.effects().for_transaction(tx_hash).call()
        for e in eff["_embedded"]["records"]:
            if e["type"] == "claimable_balance_created" and e.get("balance_id"):
                return e["balance_id"]
        return None

    def build_claim_tx(self, claimant_secret: str, balance_id: str,
                       timeout_seconds: int = 180):
        if not 30 <= timeout_seconds <= 86400:
            raise ValueError("timeout_seconds must be 30..86400")
        kp = Keypair.from_secret(claimant_secret)
        source = self.server.load_account(kp.public_key)
        tx = (TransactionBuilder(source, self.passphrase, base_fee=100)
              .append_claim_claimable_balance_op(balance_id=balance_id)
              .add_text_memo("OrbitSplit:claim")
              .set_timeout(timeout_seconds).build())
        tx.sign(kp)
        return tx

    def claim_escrow(self, claimant_secret: str, balance_id: str) -> dict:
        tx = self.build_claim_tx(claimant_secret, balance_id)
        resp = self._submit(tx)
        return {"hash": resp["hash"], "successful": resp["successful"],
                "explorer": f"https://stellar.expert/explorer/{self.network}/tx/{resp['hash']}"}

    # -- verification / tracking -----------------------------------------
    def verify_tx(self, tx_hash: str) -> dict:
        tx = self.server.transactions().transaction(tx_hash).call()
        ops = self.server.operations().for_transaction(tx_hash).call()
        payments = [{"to": op["to"], "amount": op["amount"], "asset": op["asset_type"]}
                    for op in ops["_embedded"]["records"] if op["type"] == "payment"]
        return {"hash": tx["hash"], "successful": tx["successful"],
                "ledger": tx["ledger"], "memo": tx.get("memo"),
                "payments": payments,
                "total_paid_xlm": stroops_to_xlm(
                    sum(int(round(float(p["amount"]) * 10_000_000)) for p in payments))}
