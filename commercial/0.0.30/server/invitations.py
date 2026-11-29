"""Private sandbox invitation registry. Administrator-controlled local SQLite only."""
import hashlib
import os
import re
import secrets
import sqlite3
import stat
import time
from contextlib import closing, contextmanager
from pathlib import Path
from license_guard import decode_segment, ref
from .beta import Denied

MAX_TTL = 30 * 86400
MAX_BINDINGS = 1000


def digest(token):
    if not isinstance(token, str) or len(token) != 43 or len(decode_segment(token)) != 32:
        raise Denied()
    return hashlib.sha256(token.encode('ascii')).hexdigest()


class Invitations:
    def __init__(self, path, clock=None):
        self.path = Path(path).absolute()
        self.clock = clock or (lambda: int(time.time()))
        self._check_file()
        with closing(self._connect()) as db:
            if db.execute('PRAGMA user_version').fetchone() != (1,):
                raise ValueError('unsupported invitation database')

    @staticmethod
    def _check_parent(path):
        st = path.parent.stat()
        if not stat.S_ISDIR(st.st_mode) or (os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
            raise ValueError('private administrator directory required')

    def _check_file(self):
        self._check_parent(self.path)
        st = self.path.lstat()
        if not stat.S_ISREG(st.st_mode) or (os.name == 'posix' and (st.st_uid != os.getuid() or st.st_mode & 0o077)):
            raise ValueError('private regular database required')

    @classmethod
    def create(cls, path, clock=None):
        path = Path(path).absolute()
        cls._check_parent(path)
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript('''BEGIN IMMEDIATE;
                    CREATE TABLE invitations (
                      subscription TEXT PRIMARY KEY, customer TEXT NOT NULL UNIQUE,
                      digest TEXT NOT NULL UNIQUE, created INTEGER NOT NULL,
                      expires INTEGER NOT NULL, revoked INTEGER,
                      CHECK (expires > created), CHECK (revoked IS NULL OR revoked >= created)
                    );
                    PRAGMA user_version=1;
                    COMMIT;''')
        except Exception:
            path.unlink()
            raise
        return cls(path, clock)

    def _connect(self):
        self._check_file()
        return sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, timeout=2, isolation_level=None)

    @contextmanager
    def _write(self):
        with closing(self._connect()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                yield db
                db.execute('COMMIT')
            except BaseException:
                db.execute('ROLLBACK')
                raise

    def _now(self):
        now = self.clock()
        if type(now) is not int or not 0 < now <= 2**63-1-MAX_TTL:
            raise ValueError('invalid clock')
        return now

    def _expiry(self, ttl):
        if type(ttl) is not int or not 1 <= ttl <= MAX_TTL:
            raise ValueError('invalid invitation lifetime')
        now = self._now()
        return now, now + ttl

    def issue(self, customer, subscription, ttl):
        if not ref(customer, 'cus_') or not ref(subscription, 'sub_'):
            raise ValueError('invalid identity')
        now, expires = self._expiry(ttl)
        token = secrets.token_urlsafe(32)
        with self._write() as db:
            if db.execute('SELECT count(*) FROM invitations').fetchone()[0] >= MAX_BINDINGS:
                raise ValueError('invitation capacity reached')
            db.execute('INSERT INTO invitations VALUES (?, ?, ?, ?, ?, NULL)',
                       (subscription, customer, digest(token), now, expires))
        return token

    def rotate(self, subscription, ttl):
        if not ref(subscription, 'sub_'):
            raise ValueError('invalid identity')
        now, expires = self._expiry(ttl)
        token = secrets.token_urlsafe(32)
        with self._write() as db:
            if db.execute('UPDATE invitations SET digest=?, created=?, expires=? WHERE subscription=? AND revoked IS NULL AND created<=?',
                          (digest(token), now, expires, subscription, now)).rowcount != 1:
                raise Denied()
        return token

    def revoke(self, subscription):
        if not ref(subscription, 'sub_'):
            raise ValueError('invalid identity')
        now = self._now()
        with self._write() as db:
            if db.execute('UPDATE invitations SET revoked=? WHERE subscription=? AND revoked IS NULL AND created<=?',
                          (now, subscription, now)).rowcount == 1:
                return True
            row = db.execute('SELECT revoked FROM invitations WHERE subscription=?', (subscription,)).fetchone()
            if row is not None and row[0] is not None:
                return False
            raise Denied()

    def auth(self, token):
        try:
            key = digest(token)
        except (ValueError, TypeError):
            raise Denied() from None
        now = self._now()
        with closing(self._connect()) as db:
            row = db.execute('SELECT customer, subscription FROM invitations WHERE digest=? AND revoked IS NULL AND created<=? AND expires>?',
                             (key, now, now)).fetchone()
        if row is None:
            raise Denied()
        return row
