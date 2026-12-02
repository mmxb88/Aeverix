"""Explicit, operator-supplied Managed admission. Never infer country from OIDC."""
from dataclasses import dataclass
import json
from types import MappingProxyType

from .beta import Denied
from .checkout_binding import AuthenticatedBuyer
from .live_buyer_identity import LiveBuyerDirectory
from .live_webhooks import valid

MAX_BYTES = 8192
MAX_ENTRIES = 20
_PRINCIPAL = r"[0-9a-f]{64}"
_CUSTOMER = r"cus_[A-Za-z0-9]{1,120}"
_MARKET = r"[A-Z]{2}"


def _unique(pairs):
    out = {}
    for name, value in pairs:
        if name in out:
            raise ValueError("duplicate cohort field")
        out[name] = value
    return out


@dataclass(frozen=True, slots=True)
class _Entry:
    market: str
    customer: str


class LiveCohort:
    """Allow pre-approved OIDC subjects, markets and exact Taskora customer IDs.

    Policy must come from operator-owned private configuration, never request
    data. A disabled buyer is denied for both issuance and existing sessions.
    Market/roster policy changes require a controlled process reload.
    """

    def __init__(self, *, directory, markets, entries, read_customer=None):
        if type(directory) is not LiveBuyerDirectory or (read_customer is not None
                                                         and not callable(read_customer)):
            raise ValueError("exact Live buyer directory required")
        if (type(markets) is not list or not 1 <= len(markets) <= MAX_ENTRIES
                or not all(valid(m, _MARKET) for m in markets)
                or len(frozenset(markets)) != len(markets)):
            raise ValueError("explicit market allowlist required")
        if type(entries) is not list or not 1 <= len(entries) <= MAX_ENTRIES:
            raise ValueError("bounded explicit customer cohort required")
        allowed, rows, customers = frozenset(markets), {}, set()
        for row in entries:
            if (type(row) is not dict or set(row) != {"principal", "market", "customer"}
                    or not valid(row["principal"], _PRINCIPAL)
                    or not valid(row["market"], _MARKET) or row["market"] not in allowed
                    or not valid(row["customer"], _CUSTOMER)
                    or row["principal"] in rows or row["customer"] in customers):
                raise ValueError("invalid or ambiguous Managed cohort entry")
            rows[row["principal"]] = _Entry(row["market"], row["customer"])
            customers.add(row["customer"])
        self._directory = directory
        self._rows = MappingProxyType(rows)
        self._read_customer = read_customer
        self.issuer, self.audience = directory.issuer, directory.audience

    @classmethod
    def from_json(cls, *, directory, raw, read_customer=None):
        if type(raw) is not str or len(raw) > MAX_BYTES or not raw.isascii():
            raise ValueError("explicit bounded ASCII cohort policy required")
        try:
            policy = json.loads(raw, object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            raise ValueError("malformed Managed cohort policy") from None
        if type(policy) is not dict or set(policy) != {"markets", "entries"}:
            raise ValueError("exact Managed cohort fields required")
        return cls(directory=directory, markets=policy["markets"], entries=policy["entries"],
                   read_customer=read_customer)

    def resolve(self, verified_subject):
        principal = self._directory.principal(verified_subject)
        record = self._rows.get(principal)
        if record is None:
            raise Denied()
        try:
            buyer = self._directory.resolve(verified_subject)
        except Denied:
            if self._read_customer is None:
                raise
            buyer = self._directory.enrol(verified_subject, record.customer,
                                          read_customer=self._read_customer)
        if not self.admit(buyer):
            raise Denied()
        return buyer

    def admit(self, buyer):
        if (type(buyer) is not AuthenticatedBuyer or not valid(buyer.principal, _PRINCIPAL)
                or not valid(buyer.customer, _CUSTOMER)):
            return False
        record = self._rows.get(buyer.principal)
        return (record is not None and record.customer == buyer.customer
                and self._directory.recheck_buyer(buyer) is True)

    def recheck_buyer(self, buyer):
        return self.admit(buyer)
