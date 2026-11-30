"""Offline candidate for authenticated initial Live Checkout-to-buyer binding.

No Stripe transport, HTTP endpoint, keys, provider URLs or email-based identity.
The caller supplies trusted authentication and future provider adapters.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import secrets
import sqlite3
import time

from .beta import Denied
from .live_webhooks import LiveInbox, valid
from .stripe_lookup import check, one
from .stripe_money_policy import checkout_total

APP_ID = 0x41455642
TTL = 3600
MAX_INTENTS = 10000


@dataclass(frozen=True)
class AuthenticatedBuyer:
    """Created server-side only, by the application's independent IdP adapter."""

    principal: str
    customer: str


@dataclass(frozen=True)
class CreateIntent:
    """Immutable parameters for a trusted server Checkout creation adapter.

    Send nonce as both client_reference_id and Idempotency-Key on retries;
    use the supplied pre-bound customer and fixed subscription price. Never
    accept a pre-existing Payment Link, browser session ID or email here.
    """

    nonce: str
    customer: str
    price: str
    product: str
    expires_at: int


class CheckoutBinding:
    mode, live, app_id = 'live', True, APP_ID

    @classmethod
    def _extra_schema(cls, db):
        pass

    def _valid_session(self, session):
        return valid(session,rf'cs_{self.mode}_[A-Za-z0-9]{{1,120}}')

    def __init__(self, path, *, authenticate, price, product, clock=time.time):
        if not callable(authenticate) or not callable(clock) or not valid(price, r'price_[A-Za-z0-9]{1,120}') or not valid(product, r'prod_[A-Za-z0-9_]{1,123}'):
            raise ValueError('trusted identity provider and fixed policy required')
        self.path = Path(path).absolute()
        self._authenticate = authenticate
        self.policy = (price, product)
        self._clock = clock
        with self._tx():
            pass

    @classmethod
    def create(cls, path, *, authenticate, price, product, clock=time.time):
        path = Path(path).absolute()
        LiveInbox._private(path.parent, True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db:
                db.execute('PRAGMA synchronous=EXTRA')
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    db.execute(f'PRAGMA application_id={cls.app_id}')
                    db.execute('PRAGMA user_version=1')
                    db.execute('CREATE TABLE checkout_policy (price TEXT NOT NULL, product TEXT NOT NULL)')
                    db.execute('INSERT INTO checkout_policy VALUES (?,?)',(price,product))
                    db.execute('CREATE TABLE bindings (principal TEXT PRIMARY KEY NOT NULL, customer TEXT UNIQUE NOT NULL, nonce TEXT UNIQUE NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL, session TEXT UNIQUE, subscription TEXT UNIQUE, invoice TEXT UNIQUE)')
                    cls._extra_schema(db)
            return cls(path,authenticate=authenticate,price=price,product=product,clock=clock)
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    @contextmanager
    def _tx(self):
        LiveInbox._private(self.path.parent, True)
        LiveInbox._private(self.path)
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=2)) as db:
            if db.execute('PRAGMA journal_mode').fetchone()[0]!='delete':
                raise ValueError('wrong durability policy')
            db.execute('PRAGMA synchronous=EXTRA')
            with db:
                db.execute('BEGIN IMMEDIATE')
                if (db.execute('PRAGMA application_id').fetchone()[0]!=self.app_id
                        or db.execute('PRAGMA user_version').fetchone()[0]!=1
                        or db.execute('SELECT price,product FROM checkout_policy').fetchall()!=[self.policy]):
                    raise ValueError('wrong Live checkout store or policy')
                yield db

    def _buyer(self):
        buyer=self._authenticate()
        if (type(buyer) is not AuthenticatedBuyer or not valid(buyer.principal,r'[0-9a-f]{64}')
                or not valid(buyer.customer,r'cus_[A-Za-z0-9]{1,120}')):
            raise Denied()
        return buyer

    def _now(self):
        now=int(self._clock())
        if not 0 < now < 2**63-1-TTL:
            raise Denied()
        return now

    @staticmethod
    def _row(db,buyer):
        row=db.execute('SELECT customer,nonce,created,expires,session,subscription,invoice FROM bindings WHERE principal=?',(buyer.principal,)).fetchone()
        if row is not None and row[0]!=buyer.customer:
            raise Denied()
        return row

    def start(self, create_checkout, *, resume=None):
        """Find/create one durable Checkout intent for this authenticated buyer.

        Reserve and commit nonce before the adapter runs. Holding the second
        transaction prevents local races; the adapter must still implement
        provider-side idempotency for timeout/restart before local commit. No
        automatic rebinding or new Checkout after ambiguous expiry.
        """
        buyer=self._buyer()
        now=self._now()
        with self._tx() as db:
            row=self._row(db,buyer)
            if row is None:
                if (db.execute('SELECT count(*) FROM bindings').fetchone()[0]>=MAX_INTENTS
                        or db.execute('SELECT 1 FROM bindings WHERE customer=?',(buyer.customer,)).fetchone()):
                    raise Denied()
                db.execute('INSERT INTO bindings (principal,customer,nonce,created,expires) VALUES (?,?,?,?,?)',
                           (buyer.principal,buyer.customer,secrets.token_hex(32),now,now+TTL))
        if self._buyer()!=buyer:
            raise Denied()
        with self._tx() as db:
            customer,nonce,created,expires,session,subscription,invoice=self._row(db,buyer)
            if subscription is not None or not created<=self._now()<expires:
                raise Denied()
            request=CreateIntent(nonce,customer,*self.policy,expires)
            if session is None:
                if expires - self._now() < 1805:
                    raise Denied()
                result=create_checkout(request)
                try:
                    session=result['id']
                    if not self._valid_session(session):
                        raise Denied()
                    check(result,object='checkout.session',id=session,livemode=self.live,mode='subscription',
                          client_reference_id=nonce,customer=customer,status='open',expires_at=expires)
                    if not self._now()<expires or self._buyer()!=buyer:
                        raise Denied()
                except (KeyError,IndexError,ValueError,TypeError):
                    raise Denied() from None
                db.execute('UPDATE bindings SET session=? WHERE principal=?',(session,buyer.principal))
        if resume is not None:
            if self._buyer()!=buyer or not self._now()<expires:
                raise Denied()
            return resume(session, request)
        return session

    def verify_checkout(self, read_checkout, read_items):
        """Read only the stored session from trusted provider API, never a redirect."""
        buyer=self._buyer()
        with self._tx() as db:
            row=self._row(db,buyer)
            if row is None or row[4] is None:
                raise Denied()
            customer,nonce,created,expires,session,old_sub,old_invoice=row
            try:
                result=read_checkout(session)
                sub,invoice=result['subscription'],result['invoice']
                if not valid(sub,r'sub_[A-Za-z0-9]{1,120}') or not valid(invoice,r'in_[A-Za-z0-9]{1,120}'):
                    raise Denied()
                check(result,object='checkout.session',id=session,livemode=self.live,mode='subscription',
                      client_reference_id=nonce,customer=customer,status='complete',payment_status='paid',
                      expires_at=expires,currency='usd',amount_subtotal=1900)
                item=one(read_items(session))
                gross=checkout_total(result,item,1900,live=self.live)
                check(result,amount_total=gross)
                check(item,object='item',quantity=1,currency='usd',amount_subtotal=1900,amount_total=gross)
                price,product=self.policy
                check(item['price'],id=price,product=product,livemode=self.live,currency='usd',unit_amount=1900,type='recurring')
                check(item['price']['recurring'],interval='month',interval_count=1,usage_type='licensed')
                if old_sub is not None and (old_sub,old_invoice)!=(sub,invoice):
                    raise Denied()
                if self._buyer()!=buyer:
                    raise Denied()
                if old_sub is None:
                    db.execute('UPDATE bindings SET subscription=?,invoice=? WHERE principal=?',(sub,invoice,buyer.principal))
            except (KeyError,IndexError,ValueError,TypeError,sqlite3.IntegrityError):
                raise Denied() from None
        return invoice,customer,sub

    def authorize_delivery(self, invoice, customer, subscription, price):
        """Use as LiveDelivery authorizer, only in authenticated server context."""
        buyer=self._buyer()
        if customer!=buyer.customer or price!=self.policy[0]:
            return None
        with self._tx() as db:
            row=self._row(db,buyer)
            if row is None or row[4] is None or row[5:]!=(subscription,invoice) or row[5] is None:
                return None
        return buyer.principal
