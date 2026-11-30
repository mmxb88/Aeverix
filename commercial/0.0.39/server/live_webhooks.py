"""Live-only receipt staging for a shared Stripe merchant; never grants access."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import time
from contextlib import closing

APP_ID = 0x4145564C
MAX_BODY = 256 * 1024
MAX_RECEIPTS = 10000


class Rejected(ValueError):
    pass


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Rejected('duplicate key')
        result[key] = value
    return result


def valid(value, pattern):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def authenticate(raw, signature, secret, now, price):
    if (type(raw) is not bytes or not 0 < len(raw) <= MAX_BODY or
            not valid(secret, r'whsec_[A-Za-z0-9_]{16,200}') or
            type(signature) is not str or len(signature) > 2048 or type(now) is not int):
        raise Rejected('invalid signed request')
    timestamps, hashes = [], []
    for field in signature.split(','):
        name, sep, value = field.partition('=')
        if not sep:
            raise Rejected('invalid signature')
        if name == 't': timestamps.append(value)
        if name == 'v1': hashes.append(value)
    if (len(timestamps) != 1 or not valid(timestamps[0], r'[0-9]{1,12}') or
            not 1 <= len(hashes) <= 8 or any(not valid(v, r'[0-9a-f]{64}') for v in hashes) or
            abs(now-int(timestamps[0])) > 300):
        raise Rejected('invalid signature')
    mac = hmac.new(secret.encode('ascii'), timestamps[0].encode('ascii')+b'.'+raw, hashlib.sha256).hexdigest()
    if not any([hmac.compare_digest(mac, v) for v in hashes]):
        raise Rejected('invalid signature')
    try:
        event = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
        if (type(event) is not dict or event.get('object') != 'event' or event.get('livemode') is not True
                or event.get('account') is not None or event.get('context') is not None
                or not valid(event.get('id'), r'evt_[A-Za-z0-9]{1,120}') or type(event.get('type')) is not str):
            raise Rejected('invalid Live event')
        kind = event['type']
        if kind not in ('checkout.session.completed', 'invoice.paid'):
            return None
        obj = event['data']['object']
        if obj['livemode'] is not True:
            raise Rejected('mixed mode')
        if kind == 'checkout.session.completed':
            if obj['object'] != 'checkout.session' or not valid(obj['id'], r'cs_live_[A-Za-z0-9]{1,120}'):
                raise Rejected('invalid session')
            metadata = obj.get('metadata')
        else:
            if obj['object'] != 'invoice' or not valid(obj['id'], r'in_[A-Za-z0-9]{1,120}'):
                raise Rejected('invalid invoice')
            parent = obj.get('parent') or {}
            if parent.get('type') != 'subscription_details':
                return None
            metadata = (parent.get('subscription_details') or {}).get('metadata')
        # Routing hint only, never payment, price, or ownership proof.
        if type(metadata) is not dict or metadata.get('project') != 'aevrix' or metadata.get('price_id') != price:
            return None
        return event['id'], kind, obj['id']
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise Rejected('invalid event') from None


class LiveInbox:
    def __init__(self, path, *, price, secret, sandbox_secret_sha256):
        if (not valid(price, r'price_[A-Za-z0-9_]{1,120}') or not valid(secret, r'whsec_[A-Za-z0-9_]{16,200}') or
                not valid(sandbox_secret_sha256, r'[0-9a-f]{64}') or
                hmac.compare_digest(hashlib.sha256(secret.encode('ascii')).hexdigest(), sandbox_secret_sha256)):
            raise ValueError('distinct Live webhook configuration required')
        self.path = Path(path).absolute()
        self.price, self._secret = price, secret
        with closing(self._connect()) as db:
            self._schema(db)

    @staticmethod
    def _private(path, directory=False):
        info = path.lstat()
        if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
            raise ValueError('private regular path required')
        if os.name == 'posix' and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError('private permissions required')

    def _connect(self):
        self._private(self.path.parent, True)
        self._private(self.path)
        return sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=2)

    def _schema(self, db):
        if (db.execute('PRAGMA application_id').fetchone()[0] != APP_ID or
                db.execute('PRAGMA user_version').fetchone()[0] != 2 or
                db.execute('SELECT price FROM live_policy').fetchall() != [(self.price,)]):
            raise ValueError('wrong Live inbox or policy')

    @classmethod
    def create(cls, path, *, price, secret, sandbox_secret_sha256):
        path = Path(path).absolute()
        cls._private(path.parent, True)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('BEGIN IMMEDIATE')
                db.execute(f'PRAGMA application_id={APP_ID}')
                db.execute('PRAGMA user_version=2')
                db.execute('CREATE TABLE live_policy (price TEXT NOT NULL)')
                db.execute('INSERT INTO live_policy VALUES (?)', (price,))
                db.execute('CREATE TABLE receipts (event_id TEXT PRIMARY KEY, kind TEXT NOT NULL, object_id TEXT NOT NULL, received INTEGER NOT NULL, UNIQUE(kind, object_id))')
            return cls(path, price=price, secret=secret, sandbox_secret_sha256=sandbox_secret_sha256)
        except BaseException:
            path.unlink(missing_ok=True)
            raise

    def receive(self, raw, signature, *, now=None):
        now = int(time.time()) if now is None else now
        receipt = authenticate(raw, signature, self._secret, now, self.price)
        if receipt is None:
            return 'ignored'
        eid, kind, oid = receipt
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            self._schema(db)
            previous = db.execute('SELECT kind, object_id FROM receipts WHERE event_id=?', (eid,)).fetchone()
            if previous is not None:
                if previous != (kind, oid):
                    raise Rejected('conflicting event identifier')
                return 'duplicate'
            if db.execute('SELECT 1 FROM receipts WHERE kind=? AND object_id=?', (kind, oid)).fetchone():
                return 'duplicate'
            if db.execute('SELECT count(*) FROM receipts').fetchone()[0] >= MAX_RECEIPTS:
                raise sqlite3.OperationalError('Live inbox capacity reached')
            db.execute('INSERT INTO receipts VALUES (?,?,?,?)', (eid, kind, oid, now))
        return 'queued'
