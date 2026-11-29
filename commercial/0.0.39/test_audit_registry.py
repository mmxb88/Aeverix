import tempfile
import unittest
from pathlib import Path
from server.audit import Audit, AuditError
from server.beta import Denied
from server.invitations import Invitations

class AuditRegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'registry.sqlite'
        self.audit = Audit(b'a'*32)
        self.old = Invitations.create(self.path)
        self.store = Invitations.enable_audit(self.path, self.audit)

    def test_legacy_writer_refused(self):
        with self.assertRaises(AuditError):
            self.old.issue('cus_x', 'sub_x', 60)
        with self.assertRaises(AuditError):
            Invitations(self.path)

    def test_key_mismatch_empty_journal(self):
        with self.assertRaises(AuditError):
            Invitations(self.path, audit=Audit(b'b'*32))

    def test_mutations_and_access(self):
        token = self.store.issue('cus_x','sub_x',60)
        self.store.record_access('license_issue','sub_x','allowed',token,('cus_x','sub_x'))
        new = self.store.rotate('sub_x',60)
        self.store.record_access('download','sub_x','allowed',new,('cus_x','sub_x'))
        self.assertTrue(self.store.revoke('sub_x'))
        self.assertEqual(self.store.audit_checkpoint()[0],5)
        with self.assertRaises(Denied):
            self.store.record_access('download','sub_x','allowed',new,('cus_x','sub_x'))

    def test_audit_failure_rolls_back_mutation(self):
        token = self.store.issue('cus_x','sub_x',60)
        original = self.audit.append
        def fail(*a, **kw):
            raise AuditError('synthetic failure')
        self.audit.append = fail
        with self.assertRaises(AuditError):
            self.store.rotate('sub_x',60)
        self.audit.append = original
        self.assertEqual(self.store.auth(token),('cus_x','sub_x'))
        self.assertEqual(self.store.audit_checkpoint()[0],1)
