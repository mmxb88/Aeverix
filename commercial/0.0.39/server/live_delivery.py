"""Private operator-only durable Live fulfilment candidate; no HTTP/customer endpoint."""
import hmac
import json
import os
import time
from contextlib import closing
from pathlib import Path
import sqlite3

from cryptography.exceptions import InvalidSignature

from license_guard import LicenseError, decode_segment, ref, unique
from .beta import Denied
from .live_license import LiveIssuer, verify_live
from .live_webhooks import LiveInbox, valid

APP_ID = 0x41455644
MAX_RECORDS = 10000
RECORD_DOMAIN = b"aevrix:professional:live:delivery-record:v1\x00"


class LiveDelivery:
    """One committed bundle per invoice. No unauthenticated recovery or renewal."""

    def __init__(self, path, *, issuer, authorize_buyer):
        if type(issuer) is not LiveIssuer or not callable(authorize_buyer):
            raise ValueError('operator identity authorization required')
        self.path = Path(path).absolute()
        self._issuer = issuer
        self._authorize_buyer = authorize_buyer
        with closing(self._connect()) as db:
            self._schema(db)

    @staticmethod
    def _policy(issuer):
        if (type(issuer) is not LiveIssuer or issuer.price != issuer._policy.price
                or not ref(issuer.price, 'price_') or not ref(issuer._policy.product, 'prod_')
                or not valid(issuer.public, r'[0-9a-f]{64}')):
            raise Denied()
        return issuer.price, issuer._policy.product, issuer.public

    @classmethod
    def create(cls, path, *, issuer, authorize_buyer):
        if not callable(authorize_buyer):
            raise ValueError('operator identity authorization required')
        policy = cls._policy(issuer)
        path = Path(path).absolute()
        LiveInbox._private(path.parent, True)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db:
                db.execute('PRAGMA journal_mode=DELETE')
                db.execute('PRAGMA synchronous=EXTRA')
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    db.execute(f'PRAGMA application_id={APP_ID}')
                    db.execute('PRAGMA user_version=2')
                    db.execute('CREATE TABLE policy (price TEXT NOT NULL, product TEXT NOT NULL, signer TEXT NOT NULL)')
                    db.execute('INSERT INTO policy VALUES (?,?,?)', policy)
                    db.execute('CREATE TABLE revoked (subscription TEXT PRIMARY KEY NOT NULL)')
                    db.execute('CREATE TABLE delivery (invoice TEXT PRIMARY KEY NOT NULL, customer TEXT NOT NULL, subscription TEXT NOT NULL, principal TEXT NOT NULL, token TEXT NOT NULL, signature BLOB NOT NULL)')
            return cls(path, issuer=issuer, authorize_buyer=authorize_buyer)
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def _connect(self):
        LiveInbox._private(self.path.parent, True)
        LiveInbox._private(self.path)
        db = sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=2)
        try:
            if db.execute('PRAGMA journal_mode').fetchone()[0] != 'delete':
                raise ValueError('unsupported durability mode')
            db.execute('PRAGMA synchronous=EXTRA')
            return db
        except BaseException:
            db.close()
            raise

    def _schema(self, db):
        if (db.execute('PRAGMA application_id').fetchone()[0] != APP_ID
                or db.execute('PRAGMA user_version').fetchone()[0] != 2
                or db.execute('SELECT price, product, signer FROM policy').fetchall()
                != [self._policy(self._issuer)]):
            raise ValueError('wrong delivery store or policy')

    def issue_from_paid_receipt(self, inbox, *, invoice, customer, subscription, current_cycle=False):
        return self._process(inbox, invoice, customer, subscription, required_token=None,
                             current_cycle=current_cycle)

    def verify_committed(self, inbox, *, invoice, customer, subscription, token, current_cycle=False):
        if not valid(token, r'[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}'):
            raise Denied()
        return self._process(inbox, invoice, customer, subscription, required_token=token,
                             current_cycle=current_cycle)

    def revoke_subscription(self, subscription):
        """Trusted private operator only. Persists denial even before first issue."""
        if not ref(subscription, 'sub_'):
            raise Denied()
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._schema(db)
            db.execute('INSERT OR IGNORE INTO revoked VALUES (?)', (subscription,))

    def _process(self, inbox, invoice, customer, subscription, required_token, *, current_cycle):
        """Call from trusted operator execution only, after authenticating the buyer.

        authorize_buyer is operator-owned and must return a stable opaque 256-bit
        principal for this exact tuple, or deny. No user-provided boolean, event
        email, or browser redirect is used. Returns only after SQLite commits.
        """
        issuer = self._issuer
        if (type(current_cycle) is not bool or type(inbox) is not LiveInbox or inbox.price != issuer.price
                or not valid(invoice, r'in_[A-Za-z0-9]{1,120}')
                or not ref(customer, 'cus_') or not ref(subscription, 'sub_')):
            raise Denied()
        principal = self._authorize_buyer(invoice, customer, subscription, issuer.price)
        if not valid(principal, r'[0-9a-f]{64}'):
            raise Denied()
        # Authenticate against the immutable initial Checkout invoice first.
        # Renewals use only the current paid invoice of that same Stripe
        # customer/subscription; a browser never supplies the new invoice.
        origin_invoice = invoice
        if current_cycle and required_token is not None:
            with closing(self._connect()) as db:
                self._schema(db)
                if not db.execute("""SELECT 1 FROM delivery
                     WHERE customer=? AND subscription=? AND principal=? AND token=?""",
                                  (customer,subscription,principal,required_token)).fetchone():
                    raise Denied()
        current = issuer.check_current_invoice(customer, subscription) if current_cycle else None
        if current is not None:
            invoice = current[0].invoice_id
        with closing(inbox._connect()) as receipts:
            inbox._schema(receipts)
            if not receipts.execute('SELECT 1 FROM receipts WHERE kind=? AND object_id=?',
                                    ('invoice.paid', invoice)).fetchone():
                raise Denied()
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._schema(db)
            if db.execute('SELECT 1 FROM revoked WHERE subscription=?', (subscription,)).fetchone():
                raise Denied()
            row = db.execute('SELECT customer,subscription,principal,token,signature FROM delivery WHERE invoice=?',
                             (invoice,)).fetchone()
            if row is None:
                if db.execute('SELECT count(*) FROM delivery').fetchone()[0] >= MAX_RECORDS:
                    raise Denied()
            elif row[:2] != (customer, subscription) or not hmac.compare_digest(row[2], principal):
                raise Denied()
            if required_token is not None and (row is None or not hmac.compare_digest(row[3], required_token)):
                raise Denied()
            if current is None:
                evidence, now = issuer.check_invoice(customer, subscription, invoice)
            else:
                evidence, checked = current
                now = int(time.time())
                if not 0 <= now-checked <= 5 or not evidence.paid_from <= now < evidence.paid_through:
                    raise Denied()
                # The directory and permanent ownership are checked again before
                # committing the record after the paid-invoice lookup.
                confirmed = self._authorize_buyer(origin_invoice, customer, subscription, issuer.price)
                if not valid(confirmed, r'[0-9a-f]{64}') or not hmac.compare_digest(confirmed,principal):
                    raise Denied()
            trust = issuer.trust(customer, subscription)
            def record_for(value):
                return RECORD_DOMAIN + json.dumps(
                    [invoice, customer, subscription, *self._policy(issuer), principal, value],
                    separators=(',', ':')).encode('ascii')

            token = issuer._sign(customer, subscription, evidence.paid_through, now) if row is None else row[3]
            refreshed = False
            try:
                if row is not None:
                    if type(row[4]) is not bytes or len(row[4]) != 64:
                        raise Denied()
                    issuer._key.public_key().verify(row[4], record_for(token))
                    if current_cycle and required_token is None:
                        # Validate the signed old record at its own issuance time;
                        # only an expired, intact record in the same paid cycle may
                        # rotate. Never relax the client or download verifier.
                        historical = json.loads(decode_segment(token.split('.', 1)[0]),
                                                object_pairs_hook=unique)
                        issued = historical['issued_at']
                        prior = verify_live(token, trust, now=issued)
                        if not evidence.paid_from <= prior['issued_at'] <= now:
                            raise Denied()
                        if prior['expires_at'] <= now:
                            token = issuer._sign(customer, subscription, evidence.paid_through, now)
                            refreshed = True
                claims = verify_live(token, trust, now=now)
                if not evidence.paid_from <= claims['issued_at'] < claims['expires_at'] <= evidence.paid_through:
                    raise Denied()
            except (LicenseError, InvalidSignature, ValueError, KeyError, TypeError, UnicodeError):
                raise Denied() from None
            if row is None:
                db.execute('INSERT INTO delivery VALUES (?,?,?,?,?,?)',
                           (invoice,customer,subscription,principal,token,issuer._key.sign(record_for(token))))
            elif refreshed:
                db.execute('UPDATE delivery SET token=?,signature=? WHERE invoice=?',
                           (token,issuer._key.sign(record_for(token)),invoice))
        return {'license': token, 'trust': trust}
