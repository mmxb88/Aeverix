from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from server.audit import Audit, AuditError
from server.invitations import Invitations


class AuditConcurrencyTests(unittest.TestCase):
    def test_concurrent_invitation_commits(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'db'
            Invitations.create(path)
            store = Invitations.enable_audit(path, Audit(b'a'*32))
            with ThreadPoolExecutor(max_workers=8) as pool:
                tokens = list(pool.map(lambda i: store.issue('cus_'+str(i), 'sub_'+str(i), 60), range(64)))
            self.assertEqual(len(set(tokens)), 64)
            self.assertEqual(store.audit_checkpoint()[0], 64)
            for i, token in enumerate(tokens):
                self.assertEqual(store.auth(token), ('cus_'+str(i), 'sub_'+str(i)))

    def test_subscription_grammar_matches_registry(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'db'
            Invitations.create(path)
            audit = Audit(b'a'*32)
            store = Invitations.enable_audit(path, audit)
            for i, subject in enumerate(('sub_test_x', 'sub_'+'a'*124)):
                token = store.issue('cus_'+str(i), subject, 60)
                self.assertEqual(store.auth(token)[1], subject)
            for subject in ('sub_', 'sub_'+'a'*125, 'sub_bad!'):
                with self.assertRaises(AuditError):
                    audit.subject(subject)
            self.assertEqual(store.audit_checkpoint()[0], 2)
