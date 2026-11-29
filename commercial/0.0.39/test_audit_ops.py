import os
import tempfile
import unittest
from pathlib import Path
from server.audit_ops import main, open_registry, read_checkpoint, read_private
from server.invitations import Invitations


class AuditOpsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.key, self.db, self.cp = [str(root / x) for x in ('key', 'db', 'checkpoint')]
        Invitations.create(self.db)
        self.assertEqual(main(['generate-key', '--output', self.key]), 0)
        self.assertEqual(main(['enable', '--db', self.db, '--key', self.key]), 0)

    def test_key_no_overwrite(self):
        first = read_private(self.key, 32)
        self.assertEqual(len(first), 32)
        self.assertEqual(main(['generate-key', '--output', self.key]), 3)
        self.assertEqual(read_private(self.key, 32), first)

    def test_checkpoint_and_rollback(self):
        store = open_registry(self.db, self.key)
        store.issue('cus_x', 'sub_x', 60)
        args = ['checkpoint', '--db', self.db, '--key', self.key, '--output', self.cp]
        self.assertEqual(main(args), 0)
        self.assertEqual(read_checkpoint(self.cp)[0], 1)
        self.assertEqual(main(args), 3)
        self.assertEqual(open_registry(self.db, self.key, self.cp).audit_checkpoint()[0], 1)
        with store._write() as db:
            db.execute('DELETE FROM audit_v1')
        self.assertEqual(main(['verify', '--db', self.db, '--key', self.key, '--previous', self.cp]), 3)

    @unittest.skipUnless(os.name == 'posix', 'POSIX mode bits')
    def test_private_modes(self):
        os.chmod(self.key, 0o644)
        self.assertEqual(main(['verify', '--db', self.db, '--key', self.key]), 3)

    def test_bad_checkpoint(self):
        Path(self.cp).write_bytes(b'not a checkpoint')
        with self.assertRaises(ValueError):
            read_checkpoint(self.cp)
