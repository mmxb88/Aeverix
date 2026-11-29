"""Exercise the audited admin/Checkout entry points without network access."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_checkout
from server.admin import main as admin_main
from server.audit_ops import main as audit_main, open_registry
from server.beta import Denied
from server.checkout import main as checkout_main
from server.invitations import Invitations


class AuditCLITests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / 'registry.db'
        self.key = self.root / 'audit.key'
        self.cp = self.root / 'checkpoint'
        Invitations.create(self.db)
        self.assertEqual(audit_main(['generate-key', '--output', str(self.key)]), 0)
        self.assertEqual(audit_main(['enable', '--db', str(self.db), '--key', str(self.key)]), 0)
        self.assertEqual(audit_main(['checkpoint', '--db', str(self.db), '--key', str(self.key), '--output', str(self.cp)]), 0)
        self.flags = ['--audit-key', str(self.key), '--audit-checkpoint', str(self.cp)]

    def test_admin_invite_rotate_revoke(self):
        base = ['--db', str(self.db)]
        out = self.root / 'invitation'
        rotate = self.root / 'rotated'
        invite = ['invite', '--customer', 'cus_test', '--subscription', 'sub_test', '--output', str(out)]
        self.assertEqual(admin_main(base + invite), 3)
        self.assertFalse(out.exists())
        self.assertEqual(admin_main(base + self.flags + invite), 0)
        token = out.read_text().strip()
        store = open_registry(self.db, self.key, self.cp)
        self.assertEqual(store.auth(token), ('cus_test', 'sub_test'))
        self.assertEqual(admin_main(base + self.flags + ['rotate', '--subscription', 'sub_test', '--output', str(rotate)]), 0)
        with self.assertRaises(Denied):
            store.auth(token)
        new = rotate.read_text().strip()
        self.assertEqual(store.auth(new), ('cus_test', 'sub_test'))
        self.assertEqual(admin_main(base + self.flags + ['revoke', '--subscription', 'sub_test']), 0)
        with self.assertRaises(Denied):
            store.auth(new)
        self.assertEqual(store.audit_checkpoint()[0], 3)

    def test_checkout_requires_key_and_rejects_replay(self):
        fixture = test_checkout.CheckoutTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        out = self.root / 'checkout-token'
        args = ['--db', str(self.db), '--session', fixture.session, '--customer', 'cus_test',
                '--subscription', 'sub_test', '--price', 'price_test', '--product', 'prod_test',
                '--stripe-version', '2026-09-30.preview', '--output', str(out)]
        wrong = self.root / 'wrong.key'
        self.assertEqual(audit_main(['generate-key', '--output', str(wrong)]), 0)
        with patch.dict(os.environ, {'AEVRIX_STRIPE_TEST_KEY': 'rk_test_synthetic'}), \
                patch('server.checkout.StripeTestGET', return_value=fixture.get) as factory:
            self.assertEqual(checkout_main(args), 3)
            self.assertEqual(checkout_main(args + ['--audit-key', str(wrong)]), 3)
            self.assertFalse(out.exists())
            factory.assert_not_called()
            self.assertEqual(checkout_main(args + self.flags), 0)
            self.assertEqual(len(fixture.calls), 7)
            token = out.read_text().strip()
            store = open_registry(self.db, self.key, self.cp)
            self.assertEqual(store.auth(token), ('cus_test', 'sub_test'))
            replay = self.root / 'replay'
            self.assertEqual(checkout_main(args[:-1] + [str(replay)] + self.flags), 3)
            self.assertFalse(replay.exists())
            self.assertEqual(store.audit_checkpoint()[0], 1)
