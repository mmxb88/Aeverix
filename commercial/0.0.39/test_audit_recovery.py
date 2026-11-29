import json
import tempfile
import unittest
from pathlib import Path
from server.audit import Audit, AuditError
from server.audit_ops import main as audit_main, open_registry
from server.beta import Denied
from server.invitations import Invitations
from server.recovery import main, snapshot, restore_denied


class AuditRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / 'registry.db'
        self.inventory = self.root / 'inventory.json'
        self.restored = self.root / 'denied.db'
        self.key = self.root / 'audit.key'
        self.checkpoint = self.root / 'checkpoint'
        Invitations.create(self.db)
        self.assertEqual(audit_main(['generate-key', '--output', str(self.key)]), 0)
        self.assertEqual(audit_main(['enable', '--db', str(self.db), '--key', str(self.key)]), 0)
        self.store = open_registry(self.db, self.key)
        self.active = self.store.issue('cus_active', 'sub_active', 60)
        self.revoked = self.store.issue('cus_revoked', 'sub_revoked', 60)
        self.store.revoke('sub_revoked')
        self.assertEqual(audit_main(['checkpoint', '--db', str(self.db), '--key', str(self.key), '--output', str(self.checkpoint)]), 0)

    def test_snapshot_and_denied_restore(self):
        store = open_registry(self.db, self.key, self.checkpoint)
        result = snapshot(store, self.inventory)
        self.assertEqual(result['records'], 2)
        raw = self.inventory.read_text()
        for secret in (self.active, self.revoked, 'digest', 'mac', 'audit.key'):
            self.assertNotIn(secret, raw)
        self.assertEqual(restore_denied(self.inventory, result['sha256'], self.restored), {'records': 2, 'revoked': 2})
        restored = Invitations(self.restored)
        for token in (self.active, self.revoked):
            with self.assertRaises(Denied):
                restored.auth(token)
        with self.assertRaises(Denied):
            restored.rotate('sub_active', 60)
        with self.assertRaises(Denied):
            restored.rotate('sub_revoked', 60)
        self.assertEqual(store.audit_checkpoint()[0], 3)

    def test_snapshot_rejects_tampered_chain(self):
        store = open_registry(self.db, self.key, self.checkpoint)
        with store._write() as db:
            db.execute("UPDATE audit_v1 SET outcome='denied' WHERE seq=1")
        with self.assertRaises(AuditError):
            snapshot(store, self.inventory)
        self.assertFalse(self.inventory.exists())

    def test_snapshot_rejects_rollback(self):
        store = open_registry(self.db, self.key, self.checkpoint)
        with self.store._write() as db:
            db.execute('DELETE FROM audit_v1 WHERE seq=3')
        with self.assertRaises(AuditError):
            snapshot(store, self.inventory)
        self.assertFalse(self.inventory.exists())

    def test_cli_requires_audit_key(self):
        args = ['snapshot', '--db', str(self.db), '--output', str(self.inventory)]
        self.assertEqual(main(args), 3)
        self.assertFalse(self.inventory.exists())
        self.assertEqual(main(args + ['--audit-key', str(self.key), '--audit-checkpoint', str(self.checkpoint)]), 0)
        self.assertEqual(len(json.loads(self.inventory.read_text())['records']), 2)
        self.assertEqual(main(args + ['--audit-key', str(self.key)]), 3)

    def test_legacy_snapshot_unchanged(self):
        legacy = Invitations.create(self.root / 'legacy.db')
        legacy.issue('cus_legacy', 'sub_legacy', 60)
        self.assertEqual(snapshot(legacy, self.inventory)['records'], 1)
