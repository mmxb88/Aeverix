import sqlite3
import unittest
from server.audit import Audit, AuditError

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.audit = Audit(b"k"*32)
        self.audit.initialize(self.db)

    def tearDown(self):
        self.db.close()

    def append(self, **kw):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            result = self.audit.append(self.db, ts=1700000000, event="license_issue", outcome="allowed", subscription="sub_example", **kw)
            self.db.commit()
            return result
        except BaseException:
            self.db.rollback()
            raise

    def test_chain_and_redaction(self):
        first = self.append()
        second = self.append(checkpoint=first)
        self.assertEqual(self.audit.verify(self.db, first), second)
        self.assertNotIn("sub_example", str(self.db.execute("SELECT * FROM audit_v1").fetchall()))

    def test_tamper(self):
        self.append()
        self.db.execute("UPDATE audit_v1 SET outcome='denied'")
        with self.assertRaises(AuditError):
            self.audit.verify(self.db)

    def test_truncated_tail(self):
        first = self.append()
        second = self.append()
        self.db.execute("DELETE FROM audit_v1 WHERE seq=2")
        self.assertEqual(self.audit.verify(self.db), first)
        with self.assertRaises(AuditError):
            self.audit.verify(self.db, second)

    def test_wrong_key(self):
        self.append()
        with self.assertRaises(AuditError):
            Audit(b"z"*32).verify(self.db)

    def test_rollback(self):
        self.db.execute("BEGIN IMMEDIATE")
        self.audit.append(self.db, ts=1, event="revoke", outcome="allowed")
        self.db.rollback()
        self.assertEqual(self.audit.verify(self.db)[0], 0)

    def test_invalid_input(self):
        with self.assertRaises(AuditError):
            self.audit.append(self.db, ts=1, event="invite", outcome="allowed")
        with self.assertRaises(AuditError):
            self.audit.subject("secret bearer")
