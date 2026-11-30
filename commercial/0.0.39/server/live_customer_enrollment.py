"""First-party buyer enrollment, staged only: no route, purchase, or charge."""
from dataclasses import dataclass
import hmac
from secrets import token_hex
import time

from .beta import Denied
from .checkout_binding import AuthenticatedBuyer
from .live_buyer_identity import LIMIT, MARKER, LiveBuyerDirectory
from .live_webhooks import valid
from .stripe_checkout import StripeLiveCheckoutRead
from .stripe_live_create import PRICE, PRODUCT

RETRY_WINDOW = 20 * 3600
TABLE = "customer_enrollment_v1"
CUSTOMERS = "/v1/customers"
_PRINCIPAL = r"[0-9a-f]{64}"
_CUSTOMER = r"cus_[A-Za-z0-9]{1,120}"


@dataclass(frozen=True)
class CustomerIntent:
    principal: str
    idempotency_key: str


def _project(row, principal):
    if (type(row) is not dict or not valid(row.get("id"), _CUSTOMER)
            or row.get("object") != "customer" or row.get("livemode") is not True
            or row.get("deleted", False) is not False or type(row.get("metadata")) is not dict
            or row["metadata"].get(MARKER) != principal or row["metadata"].get("project") != "aevrix"):
        raise Denied()
    return dict(id=row["id"], object="customer", livemode=True,
                metadata={MARKER: principal, "project": "aevrix"})


class StripeLiveCustomerEnrollment(StripeLiveCheckoutRead):
    """Exact Customer POST and GET with separate restricted credentials and no PII."""
    def __init__(self, *, read_key, write_key, enabled=False):
        if type(enabled) is not bool or not valid(write_key, r"rk_live_[A-Za-z0-9_]{1,240}") or read_key == write_key:
            raise ValueError("distinct restricted Live permissions required")
        self._enabled = enabled
        super().__init__(key=read_key, price=PRICE, product=PRODUCT)
        self._writer = StripeLiveCheckoutRead(key=write_key, price=PRICE, product=PRODUCT)

    def create(self, intent):
        if (not self._enabled or type(intent) is not CustomerIntent
                or not valid(intent.principal, _PRINCIPAL) or not valid(intent.idempotency_key, _PRINCIPAL)):
            raise Denied()
        row=self._writer._perform(CUSTOMERS,
              form={"metadata["+MARKER+"]": intent.principal, "metadata[project]": "aevrix"},
              idempotency=intent.idempotency_key)
        return _project(row, intent.principal)

    def retrieve(self, customer):
        if not self._enabled or not valid(customer, _CUSTOMER):
            raise Denied()
        return self._perform(CUSTOMERS+"/"+customer, form=None, idempotency=None)


class CustomerEnrollment:
    def __init__(self, directory, *, permit, clock=time.time):
        if type(directory) is not LiveBuyerDirectory or not callable(permit) or not callable(clock):
            raise ValueError("trusted buyer directory and launch policy required")
        self.directory, self._permit, self._clock = directory, permit, clock

    def initialize(self):
        """Explicit one-time migration. Never called by a request path."""
        with self.directory._tx(write=True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS "+TABLE+" ("
                       "principal TEXT PRIMARY KEY NOT NULL, "
                       "request_key TEXT UNIQUE NOT NULL, started INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS checkout_pilot_identity ("
                       "slot INTEGER PRIMARY KEY CHECK(slot=1), principal TEXT NOT NULL)")

    def verify_schema(self):
        with self.directory._tx() as db:
            db.execute("SELECT principal,request_key,started FROM "+TABLE+" LIMIT 0")

    def _reserve(self, principal):
        now = int(self._clock())
        if now <= 0:
            raise Denied()
        with self.directory._tx(write=True) as db:
            active=db.execute("SELECT customer,enabled FROM buyers WHERE principal=?",(principal,)).fetchone()
            if active is not None:
                if active[1] != 1 or not valid(active[0], _CUSTOMER):
                    raise Denied()
                return AuthenticatedBuyer(principal,active[0])
            old=db.execute("SELECT request_key,started FROM "+TABLE+" WHERE principal=?",(principal,)).fetchone()
            if old is None:
                if db.execute("SELECT count(*) FROM "+TABLE).fetchone()[0] >= LIMIT:
                    raise Denied()
                key=token_hex(32)
                db.execute("INSERT INTO "+TABLE+" VALUES (?,?,?)",(principal,key,now))
            else:
                key, when = old
                # Do not create a fresh provider request if an older attempt's outcome is unknown.
                if type(when) is not int or not 0 <= now-when < RETRY_WINDOW or not valid(key, _PRINCIPAL):
                    raise Denied()
            return CustomerIntent(principal,key)

    def enroll(self, identity, *, create_customer, read_customer):
        """Only an already verified Google subject can be bound."""
        principal=self.directory.principal(identity)
        if self._permit(principal) is not True or not callable(create_customer) or not callable(read_customer):
            raise Denied()
        reserved=self._reserve(principal)
        if type(reserved) is AuthenticatedBuyer:
            return reserved
        if self._permit(principal) is not True:
            raise Denied()
        created=_project(create_customer(reserved),principal)
        def independent_read(id_):
            confirmed=_project(read_customer(id_),principal)
            if confirmed["id"] != id_:
                raise Denied()
            return confirmed
        return self.directory.enrol(identity,created["id"],read_customer=independent_read)


class PilotGoogleIdentity:
    """Compare Google-signed Gmail claims; persist only one subject's pseudonym."""
    def __init__(self, directory, expected):
        if not valid(expected, r'[a-z0-9.]{1,64}@gmail\.com'):
            raise ValueError("exact lowercase Gmail address required")
        self._directory, self._expected = directory, expected

    def verify_schema(self):
        with self._directory._tx() as db:
            db.execute("SELECT slot,principal FROM checkout_pilot_identity LIMIT 0")

    def pin(self, identity):
        principal = self._directory.principal(identity)
        email = identity.verified_pilot_email
        if not valid(email, r'[a-z0-9.]{1,64}@gmail\.com') or not hmac.compare_digest(email, self._expected):
            raise Denied()
        with self._directory._tx(write=True) as db:
            prev = db.execute("SELECT principal FROM checkout_pilot_identity WHERE slot=1").fetchone()
            if prev is None:
                db.execute("INSERT INTO checkout_pilot_identity VALUES (1,?)", (principal,))
            elif prev != (principal,):
                raise Denied()
        return principal

    def allows(self, principal):
        if not valid(principal, _PRINCIPAL):
            return False
        with self._directory._tx() as db:
            found = db.execute("SELECT principal FROM checkout_pilot_identity WHERE slot=1").fetchone()
        return found == (principal,)
