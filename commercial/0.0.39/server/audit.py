"""Candidate authenticated audit chain; caller owns the SQLite transaction."""
import hashlib
import hmac
import json
import re
import sqlite3

EVENTS = frozenset(("invite", "rotate", "revoke", "license_issue", "download"))
OUTCOMES = frozenset(("allowed", "denied", "error"))
ZERO = "0" * 64
MAX_EVENTS = 10000
REVOCATION_RESERVE = 1000

class AuditError(RuntimeError):
    pass

class Audit:
    def __init__(self, key):
        if type(key) is not bytes or len(key) != 32 or key == bytes(32):
            raise AuditError("invalid audit key")
        self.key = key

    def _mac(self, domain, value):
        data = json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        return hmac.new(self.key, domain + b"\x00" + data, hashlib.sha256).hexdigest()

    def subject(self, subscription):
        if subscription is None:
            return None
        if not isinstance(subscription, str) or len(subscription) > 128 or not re.fullmatch(r"sub_[A-Za-z0-9_]+", subscription):
            raise AuditError("invalid subject")
        return self._mac(b"aevrix.audit.subject.v1", subscription)

    @staticmethod
    def initialize(db):
        db.execute("""CREATE TABLE audit_v1 (
            seq INTEGER PRIMARY KEY, ts INTEGER NOT NULL,
            event TEXT NOT NULL, outcome TEXT NOT NULL, subject TEXT,
            previous TEXT NOT NULL, mac TEXT NOT NULL)""")

    def _check(self, row, seq, previous):
        n, ts, event, outcome, subject, prev, mac = row
        if (n != seq or prev != previous or type(ts) is not int or not 0 < ts < 2**63
                or event not in EVENTS or outcome not in OUTCOMES
                or (subject is not None and (not isinstance(subject, str) or not re.fullmatch("[0-9a-f]{64}", subject)))
                or not isinstance(mac, str) or not re.fullmatch("[0-9a-f]{64}", mac)):
            raise AuditError("invalid audit record")
        if not hmac.compare_digest(mac, self._mac(b"aevrix.audit.row.v1", list(row[:-1]))):
            raise AuditError("audit authentication failed")
        return mac

    def verify(self, db, checkpoint=None):
        """Checkpoint must come from independent trusted storage."""
        if checkpoint is not None:
            if (not isinstance(checkpoint, (tuple, list)) or len(checkpoint) != 2
                    or type(checkpoint[0]) is not int or not 0 <= checkpoint[0] <= MAX_EVENTS
                    or not isinstance(checkpoint[1], str) or not re.fullmatch("[0-9a-f]{64}", checkpoint[1])):
                raise AuditError("invalid checkpoint")
        n, previous = 0, ZERO
        matched = checkpoint is None or tuple(checkpoint) == (0, ZERO)
        for row in db.execute("SELECT seq,ts,event,outcome,subject,previous,mac FROM audit_v1 ORDER BY seq LIMIT ?", (MAX_EVENTS+1,)):
            n += 1
            if n > MAX_EVENTS:
                raise AuditError("audit capacity exceeded")
            previous = self._check(row, n, previous)
            if checkpoint is not None and tuple(checkpoint) == (n, previous):
                matched = True
        if not matched:
            raise AuditError("checkpoint missing or inconsistent")
        return n, previous

    def append(self, db, *, ts, event, outcome, subscription=None, checkpoint=None):
        """Use BEGIN IMMEDIATE before calling; commit with the business mutation."""
        if not db.in_transaction:
            raise AuditError("explicit write transaction required")
        if type(ts) is not int or not 0 < ts < 2**63 or event not in EVENTS or outcome not in OUTCOMES:
            raise AuditError("invalid audit event")
        subject = self.subject(subscription)
        n, previous = self.verify(db, checkpoint)
        if n >= MAX_EVENTS:
            raise AuditError("audit capacity reached")
        # Preserve one slot per possible registry binding for actual revocations.
        if n >= MAX_EVENTS - REVOCATION_RESERVE and not (
                event == "revoke" and outcome == "allowed" and subject is not None):
            raise AuditError("audit revocation reserve reached")
        fields = [n+1, ts, event, outcome, subject, previous]
        mac = self._mac(b"aevrix.audit.row.v1", fields)
        db.execute("INSERT INTO audit_v1 VALUES (?,?,?,?,?,?,?)", (*fields, mac))
        return n+1, mac
