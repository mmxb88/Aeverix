"""Sandbox Stripe webhook intake. A receipt is not payment or ownership proof."""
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

MAX_BODY = 256 * 1024
MAX_RECEIPTS = 10000
TOLERANCE = 300
KINDS = {'checkout.session.completed': ('checkout.session', r'cs_test_[A-Za-z0-9]{1,120}'),
         'invoice.paid': ('invoice', r'in_[A-Za-z0-9]{1,120}')}


class Rejected(ValueError):
    pass


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Rejected('duplicate JSON key')
        result[key] = value
    return result


def authenticate(raw, signature, secret, now):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BODY:
        raise Rejected('invalid body')
    if not isinstance(secret, str) or not re.fullmatch(r'whsec_[A-Za-z0-9_]{16,200}', secret):
        raise Rejected('invalid signing secret')
    if not isinstance(signature, str) or len(signature) > 2048 or type(now) is not int:
        raise Rejected('invalid signature')
    timestamps, hashes = [], []
    for field in signature.split(','):
        name, sep, value = field.partition('=')
        if not sep:
            raise Rejected('invalid signature')
        if name == 't':
            timestamps.append(value)
        elif name == 'v1':
            hashes.append(value)
    if (len(timestamps) != 1 or not re.fullmatch(r'[0-9]{1,12}', timestamps[0])
            or not 1 <= len(hashes) <= 8 or any(not re.fullmatch(r'[0-9a-f]{64}', x) for x in hashes)):
        raise Rejected('invalid signature')
    timestamp = timestamps[0]
    if abs(now - int(timestamp)) > TOLERANCE:
        raise Rejected('expired signature')
    mac = hmac.new(secret.encode('ascii'), timestamp.encode('ascii') + b'.' + raw, hashlib.sha256).hexdigest()
    matches = [hmac.compare_digest(mac, x) for x in hashes]
    if not any(matches):
        raise Rejected('invalid signature')
    try:
        event = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
        if (not isinstance(event, dict) or event.get('object') != 'event'
                or event.get('livemode') is not False or event.get('account') is not None
                or event.get('context') is not None):
            raise Rejected('unsupported event context')
        eid, kind = event['id'], event['type']
        if not isinstance(eid, str) or not re.fullmatch(r'evt_[A-Za-z0-9]{1,120}', eid) or not isinstance(kind, str):
            raise Rejected('invalid event')
        if kind not in KINDS:
            return None
        obj = event['data']['object']
        object_type, pattern = KINDS[kind]
        if (obj['object'] != object_type or obj['livemode'] is not False
                or not isinstance(obj['id'], str) or not re.fullmatch(pattern, obj['id'])):
            raise Rejected('invalid event object')
        return eid, kind, obj['id']
    except (KeyError, TypeError, ValueError, RecursionError) as exc:
        raise Rejected('invalid event') from None


class Inbox:
    """Bounded private SQLite queue. No raw event bodies or credentials retained."""
    def __init__(self, path):
        self.path = Path(path).absolute()
        self._check()
        with closing(self._connect()) as db:
            if db.execute('PRAGMA user_version').fetchone()[0] != 1:
                raise ValueError('unsupported inbox schema')

    @staticmethod
    def _private(path, directory):
        info = path.lstat()
        if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
            raise ValueError('private regular path required')
        if os.name == 'posix' and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError('private permissions required')

    def _check(self):
        self._private(self.path.parent, True)
        self._private(self.path, False)

    @classmethod
    def create(cls, path):
        path = Path(path).absolute()
        cls._private(path.parent, True)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript('''BEGIN IMMEDIATE;
                    CREATE TABLE receipts (event_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
                    object_id TEXT NOT NULL, received INTEGER NOT NULL,
                    UNIQUE(kind, object_id));
                    PRAGMA user_version=1;
                    COMMIT;''')
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return cls(path)

    def _connect(self):
        self._check()
        return sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, timeout=2)

    def receive(self, raw, signature, secret, *, now=None):
        now = int(time.time()) if now is None else now
        receipt = authenticate(raw, signature, secret, now)
        if receipt is None:
            return 'ignored'
        eid, kind, oid = receipt
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('PRAGMA user_version').fetchone()[0] != 1:
                raise ValueError('unsupported inbox schema')
            previous = db.execute('SELECT kind, object_id FROM receipts WHERE event_id=?', (eid,)).fetchone()
            if previous is not None:
                if previous != (kind, oid):
                    raise Rejected('conflicting event identifier')
                return 'duplicate'
            if db.execute('SELECT 1 FROM receipts WHERE kind=? AND object_id=?', (kind, oid)).fetchone():
                return 'duplicate'
            if db.execute('SELECT count(*) FROM receipts').fetchone()[0] >= MAX_RECEIPTS:
                raise sqlite3.OperationalError('inbox capacity reached')
            db.execute('INSERT INTO receipts VALUES (?,?,?,?)', (eid, kind, oid, now))
        return 'queued'
