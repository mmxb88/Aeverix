import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from server.audit import Audit, AuditError, MAX_EVENTS, REVOCATION_RESERVE, ZERO
from server.audit_ops import main, open_registry
from server.beta import Denied
from server.invitations import Invitations


class AuditCapacityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / 'db'
        self.key = self.root / 'key'
        Invitations.create(self.db)
        self.assertEqual(main(['generate-key', '--output', str(self.key)]), 0)
        self.assertEqual(main(['enable', '--db', str(self.db), '--key', str(self.key)]), 0)
        self.store = open_registry(self.db, self.key)

    def test_reserve_blocks_ordinary_mutations_and_access(self):
        with patch('server.audit.MAX_EVENTS', 4), patch('server.audit.REVOCATION_RESERVE', 2):
            first = self.store.issue('cus_a', 'sub_a', 60)
            second = self.store.issue('cus_b', 'sub_b', 60)
            with self.assertRaises(AuditError):
                self.store.issue('cus_c', 'sub_c', 60)
            with self.assertRaises(AuditError):
                self.store.rotate('sub_a', 60)
            with self.assertRaises(AuditError):
                self.store.record_access('license_issue', 'sub_a', 'allowed', first, ('cus_a', 'sub_a'))
            self.assertEqual(self.store.auth(first), ('cus_a', 'sub_a'))
            self.assertTrue(self.store.revoke('sub_a'))
            self.assertFalse(self.store.revoke('sub_a'))
            self.assertTrue(self.store.revoke('sub_b'))
            self.assertEqual(self.store.audit_checkpoint()[0], 4)
            for token in (first, second):
                with self.assertRaises(Denied):
                    self.store.auth(token)

    def test_reserve_cannot_log_failed_or_anonymous_revocation(self):
        with patch('server.audit.MAX_EVENTS', 2), patch('server.audit.REVOCATION_RESERVE', 1):
            self.store.issue('cus_a', 'sub_a', 60)
            for outcome, subject in [('denied', 'sub_a'), ('allowed', None)]:
                with self.assertRaises(AuditError):
                    with self.store._write() as db:
                        self.store.audit.append(db, ts=1, event='revoke', outcome=outcome, subscription=subject)
            self.assertTrue(self.store.revoke('sub_a'))

    def test_real_capacity_boundary_and_cli(self):
        token = self.store.issue('cus_a', 'sub_a', 60)
        audit = self.store.audit
        # Construct a valid authenticated fixture without quadratic append scans.
        with self.store._write() as db:
            n, previous = audit.verify(db)
            for seq in range(n + 1, MAX_EVENTS - REVOCATION_RESERVE + 1):
                fields = [seq, 1, 'download', 'denied', None, previous]
                previous = audit._mac(b'aevrix.audit.row.v1', fields)
                db.execute('INSERT INTO audit_v1 VALUES (?,?,?,?,?,?,?)', (*fields, previous))
        with self.assertRaises(AuditError):
            self.store.record_access('download', 'sub_a', 'allowed', token, ('cus_a', 'sub_a'))
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(['verify', '--db', str(self.db), '--key', str(self.key)]), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result['ordinary_remaining'], 0)
        self.assertEqual(result['total_remaining'], REVOCATION_RESERVE)
        self.assertTrue(self.store.revoke('sub_a'))
        self.assertEqual(self.store.audit_checkpoint()[0], MAX_EVENTS - REVOCATION_RESERVE + 1)
