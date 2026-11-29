"""Local operator rehearsals; no real Stripe or hosted disk access."""
import shutil
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import test_hosted
from server.audit import AuditError
from server.audit_ops import main as audit_main
from server.beta import Denied


class HostedStorageTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_hosted.HostedTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.f = self.fixture
        self.db = Path(self.f.config['db'])
        self.cp = Path(self.f.config['checkpoint'])

    def request(self, app):
        responses = []
        body = b''.join(app({'wsgi.url_scheme':'https', 'HTTP_HOST':'example.test',
                             'PATH_INFO':'/v1/license', 'REQUEST_METHOD':'POST',
                             'HTTP_AUTHORIZATION':'Bearer '+self.f.token},
                            lambda status, headers: responses.append(status)))
        return responses[0], body

    def fresh_checkpoint(self):
        new = self.cp.with_name('new-checkpoint')
        self.assertEqual(audit_main(['checkpoint', '--db', str(self.db), '--key',
                         self.f.config['audit_key'], '--previous', str(self.cp),
                         '--output', str(new)]), 0)
        self.f.config['checkpoint'] = str(new)
        self.f.save()

    def test_restart_preserves_revocation_and_checkpoint_rejects_old_database(self):
        app = self.f.build()
        self.assertEqual(self.request(app)[0], '200 OK')
        old = self.db.with_name('old-copy')
        with closing(sqlite3.connect(self.db)) as src, closing(sqlite3.connect(old)) as dst:
            src.backup(dst)
        old.chmod(0o600)
        self.assertTrue(self.f.store.revoke('sub_test'))
        self.fresh_checkpoint()
        restarted = self.f.build()
        before = len(self.f.calls)
        self.assertEqual(self.request(restarted), ('401 Unauthorized', b''))
        self.assertEqual(len(self.f.calls), before)
        shutil.copyfile(old, self.db)
        with self.assertRaises(AuditError):
            self.f.build()

    def test_missing_database_fails_without_recreating_state(self):
        self.db.unlink()
        with self.assertRaises(FileNotFoundError):
            self.f.build()
        self.assertFalse(self.db.exists())
        self.assertEqual(self.f.factories, [])

    def test_sqlite_full_denies_delivery_and_preserves_revocation_state(self):
        app = self.f.build()
        store = app.beta.registry
        with closing(sqlite3.connect(self.db)) as db, db:
            db.executescript('CREATE TABLE test_pressure(data BLOB);'
                             'CREATE TRIGGER test_fill AFTER INSERT ON audit_v1 '
                             'BEGIN INSERT INTO test_pressure VALUES(zeroblob(1048576)); END;')
        connect = store._connect
        def constrained():
            db = connect()
            pages = db.execute('PRAGMA page_count').fetchone()[0]
            db.execute(f'PRAGMA max_page_count={pages}')
            return db
        with patch.object(store, '_connect', side_effect=constrained):
            self.assertEqual(self.request(app), ('503 Service Unavailable', b''))
            with self.assertRaises(sqlite3.Error) as error:
                store.revoke('sub_test')
            self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_FULL)
            self.assertEqual(store.audit_checkpoint()[0], 1)
            self.assertEqual(store.auth(self.f.token), ('cus_test', 'sub_test'))
        # Operator stops ingress, removes the test-only pressure source, verifies
        # the chain, then retries the revoked mutation before reopening.
        with closing(sqlite3.connect(self.db)) as db, db:
            db.executescript('DROP TRIGGER test_fill; DROP TABLE test_pressure;')
        self.assertEqual(store.audit_checkpoint()[0], 1)
        self.assertTrue(store.revoke('sub_test'))
        with self.assertRaises(Denied):
            store.auth(self.f.token)
        self.assertEqual(store.audit_checkpoint()[0], 2)
