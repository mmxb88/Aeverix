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
from .audit import Audit, AuditError, REVOCATION_RESERVE

MAX_TTL = 30 * 86400
MAX_BINDINGS = REVOCATION_RESERVE


def digest(token):
    if not isinstance(token, str) or len(token) != 43 or len(decode_segment(token)) != 32:
        raise Denied()
    return hashlib.sha256(token.encode('ascii')).hexdigest()


class Invitations:
    def __init__(self, path, clock=None, *, audit=None, checkpoint=None):
        self.path = Path(path).absolute()
        self.clock = clock or (lambda: int(time.time()))
        self.audit, self.checkpoint = audit, checkpoint
        if audit is not None and not isinstance(audit, Audit):
            raise ValueError('invalid audit configuration')
        self._check_file()
        with closing(self._connect()) as db:
            self._audit_mode(db)

    def _audit_mode(self, db):
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version == 1 and self.audit is None:
            return
        if version != 2 or self.audit is None:
            raise AuditError('registry audit configuration mismatch')
        marker = db.execute('SELECT marker FROM audit_meta').fetchall()
        if len(marker) != 1 or not isinstance(marker[0][0], str) or not secrets.compare_digest(marker[0][0], self.audit._mac(b'aevrix.audit.registry.v1', 2)):
            raise AuditError('registry audit key mismatch')
        self.audit.verify(db, self.checkpoint)

    @classmethod
    def enable_audit(cls, path, audit, clock=None):
        """Explicit offline migration. Stop every old writer before migration."""
        if not isinstance(audit, Audit):
            raise ValueError('invalid audit configuration')
        store = cls(path, clock)
        with store._write() as db:
            audit.initialize(db)
            db.execute('CREATE TABLE audit_meta (marker TEXT NOT NULL)')
            db.execute('INSERT INTO audit_meta VALUES (?)', (audit._mac(b'aevrix.audit.registry.v1', 2),))
            db.execute('PRAGMA user_version=2')
        return cls(path, clock, audit=audit)

    def _record(self, db, event, subscription, outcome='allowed'):
        if self.audit is not None:
            return self.audit.append(db, ts=self._now(), event=event, outcome=outcome, subscription=subscription, checkpoint=self.checkpoint)

    def record_access(self, event, subscription, outcome, token=None, identity=None):
        with self._write() as db:
            if self.audit is None:
                return
            if outcome == 'allowed':
                # Revalidate the invitation under the same lock as the audit commit.
                now = self._now()
                row = db.execute('SELECT customer, subscription FROM invitations WHERE digest=? AND revoked IS NULL AND created<=? AND expires>?', (digest(token), now, now)).fetchone()
                if row is None or row != identity or row[1] != subscription:
                    raise Denied()
            self._record(db, event, subscription, outcome)

    def audit_checkpoint(self):
        if self.audit is None:
            raise AuditError('audit not enabled')
        with self._write() as db:
            return self.audit.verify(db, self.checkpoint)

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
                self._audit_mode(db)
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
            self._record(db, 'invite', subscription)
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
            self._record(db, 'rotate', subscription)
        return token

    def revoke(self, subscription):
        if not ref(subscription, 'sub_'):
            raise ValueError('invalid identity')
        now = self._now()
        with self._write() as db:
            if db.execute('UPDATE invitations SET revoked=? WHERE subscription=? AND revoked IS NULL AND created<=?',
                          (now, subscription, now)).rowcount == 1:
                self._record(db, 'revoke', subscription)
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
            db.execute('BEGIN')
            self._audit_mode(db)
            row = db.execute('SELECT customer, subscription FROM invitations WHERE digest=? AND revoked IS NULL AND created<=? AND expires>?',
                             (key, now, now)).fetchone()
        if row is None:
            raise Denied()
        return row
