import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from server.audit_ops import main as audit_main, open_registry
from server.hosted import build, create_app, main
from server.invitations import Invitations
from test_stripe_lookup import fixture


class HostedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        state = root / 'state'
        independent = root / 'independent'
        state.mkdir(mode=0o700)
        independent.mkdir(mode=0o700)
        db, audit, signing = (state / n for n in ('db', 'audit', 'signing'))
        Invitations.create(db)
        self.assertEqual(audit_main(['generate-key', '--output', str(audit)]), 0)
        self.assertEqual(audit_main(['enable', '--db', str(db), '--key', str(audit)]), 0)
        self.store = open_registry(db, audit)
        self.token = self.store.issue('cus_test', 'sub_test', 600)
        checkpoint = independent / 'checkpoint'
        self.assertEqual(audit_main(['checkpoint', '--db', str(db), '--key', str(audit), '--output', str(checkpoint)]), 0)
        signing.write_bytes(os.urandom(32))
        signing.chmod(0o600)
        self.config = dict(db=str(db), audit_key=str(audit), signing_key=str(signing),
                           checkpoint=str(checkpoint), archive=str(Path(__file__).with_name('professional-original.zip').resolve()),
                           price='price_test', product='prod_test', stripe_version='2026-09-30.preview', origin='https://example.test')
        self.path = root / 'config.json'
        self.save()
        self.env = {'AEVRIX_STRIPE_TEST_KEY': 'rk_test_synthetic'}
        self.calls = []
        self.factories = []

    def save(self):
        self.path.write_text(json.dumps(self.config))
        self.path.chmod(0o600)

    def factory(self, key, version):
        self.factories.append(version)
        def get(path, query, timeout):
            self.calls.append(path)
            return fixture(self.store.clock())[path]
        return get

    def build(self):
        return build(self.path, self.env, self.factory)

    def test_factory_and_audited_request(self):
        app = self.build()
        self.assertEqual(self.calls, [])
        self.assertEqual(len(self.factories), 1)
        responses = []
        body = b''.join(app({'wsgi.url_scheme':'https', 'HTTP_HOST':'example.test',
                             'PATH_INFO':'/v1/license', 'REQUEST_METHOD':'POST',
                             'HTTP_AUTHORIZATION':'Bearer '+self.token},
                            lambda status, headers: responses.append(status)))
        self.assertEqual(responses, ['200 OK'])
        self.assertIn('license', json.loads(body))
        self.assertEqual(len(self.calls), 5)
        self.assertEqual(self.store.audit_checkpoint()[0], 2)

    def test_live_credentials_denied(self):
        for key in ('rk_live_fake', 'sk_test_fake', '', 'rk_test_'):
            self.env['AEVRIX_STRIPE_TEST_KEY'] = key
            with self.assertRaises(ValueError): self.build()
        self.assertEqual(self.factories, [])

    def test_invalid_config_before_transport(self):
        original = dict(self.config)
        for name, value in [('origin','http://example.test'), ('db','relative'),
                            ('stripe_version','latest'), ('price','wrong'), ('extra',True)]:
            self.config = dict(original, **{name:value}); self.save()
            with self.assertRaises(ValueError): self.build()
        self.assertEqual(self.factories, [])

    def test_legacy_or_wrong_checkpoint_refused(self):
        original = self.config['db']
        legacy = Path(original).with_name('legacy')
        Invitations.create(legacy)
        self.config['db'] = str(legacy); self.save()
        with self.assertRaises(Exception): self.build()
        self.config['db'] = original; self.save()
        Path(self.config['checkpoint']).write_text('aevrix.audit.checkpoint.v1 1 '+ '0'*64+'\n')
        with self.assertRaises(Exception): self.build()
        self.assertEqual(self.factories, [])

    def test_key_reuse_and_checkpoint_colocation(self):
        signing = Path(self.config['signing_key'])
        signing.write_bytes(Path(self.config['audit_key']).read_bytes())
        with self.assertRaises(ValueError): self.build()
        signing.write_bytes(os.urandom(32))
        cp = signing.with_name('cp')
        cp.write_bytes(Path(self.config['checkpoint']).read_bytes()); cp.chmod(0o600)
        self.config['checkpoint'] = str(cp); self.save()
        with self.assertRaises(ValueError): self.build()
        self.assertEqual(self.factories, [])

    def test_archive_pin_and_maintenance(self):
        with patch('server.hosted.MAINTENANCE_AT', 1):
            with self.assertRaises(ValueError): self.build()
        wrong = self.path.with_name('archive'); wrong.write_bytes(b'wrong')
        self.config['archive'] = str(wrong); self.save()
        with self.assertRaises(ValueError): self.build()
        self.assertEqual(self.factories, [])

    def test_cli_and_environment_factory(self):
        with patch.dict(os.environ, dict(self.env, AEVRIX_HOSTED_CONFIG=str(self.path))):
            self.assertEqual(main(['--config', str(self.path)]), 0)
            self.assertIsNotNone(create_app())
        with patch.dict(os.environ, {'AEVRIX_STRIPE_TEST_KEY':'rk_live_fake'}):
            self.assertEqual(main(['--config', str(self.path)]), 3)

    @unittest.skipUnless(os.name == 'posix', 'POSIX permissions')
    def test_private_configuration(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError): self.build()
        self.assertEqual(self.factories, [])
