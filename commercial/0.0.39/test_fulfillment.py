import concurrent.futures
import copy
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

from server.audit import Audit, AuditError
from server.beta import Denied
from server.fulfillment import prepare, process
from server.invitations import Invitations
from server.stripe_lookup import Unavailable
from server.webhooks import Inbox
from test_webhooks import NOW, SECRET, event, signed


class FulfillmentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.now = NOW
        self.audit = Audit(secrets.token_bytes(32))
        db = self.root/'registry'
        Invitations.create(db, lambda: self.now)
        self.store = Invitations.enable_audit(db, self.audit, lambda: self.now)
        self.reopen(self.store.audit_checkpoint())
        self.inbox = Inbox.create(self.root/'inbox')
        self.path = self.root/'plan'
        prepare(self.path, 'cs_test_Replay', 'cus_Replay', 'sub_Replay')
        self.token = json.loads(self.path.read_text())['token']
        raw, signature = signed(event('evt_replay', 'cs_test_Replay'))
        self.receipt = (raw, signature)
        self.data = json.loads((Path(__file__).parent/'fixtures'/'stripe-sandbox-replay.json').read_text())
        self.calls = []

    def reopen(self, checkpoint):
        self.store = Invitations(self.store.path, lambda: self.now, audit=self.audit, checkpoint=checkpoint)

    def queue(self):
        return self.inbox.receive(*self.receipt, SECRET, now=NOW)

    def get(self, path, query, timeout):
        self.calls.append(path)
        self.assertGreater(timeout, 0)
        self.assertLessEqual(timeout, 2)
        mapping = {'/v1/checkout/sessions/cs_test_Replay':'session',
                   '/v1/checkout/sessions/cs_test_Replay/line_items':'items',
                   '/v1/subscriptions/sub_Replay':'subscription',
                   '/v1/invoices/in_CheckoutReplay':'invoice', '/v1/invoice_payments':'payments',
                   '/v1/payment_intents/pi_Replay':'intent', '/v1/charges/ch_Replay':'charge'}
        return copy.deepcopy(self.data[mapping[path]])

    def run_plan(self, path=None):
        return process(self.inbox, self.store, path or self.path, self.get, 'price_Replay', 'prod_Replay')

    def rows(self):
        with closing(self.store._connect()) as db:
            return db.execute('SELECT * FROM invitations').fetchall()

    def test_signed_receipt_required(self):
        with self.assertRaises(Denied): self.run_plan()
        self.assertEqual(self.calls, [])
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.store.audit_checkpoint()[0], 0)

    def test_issue_reopen_and_idempotent_retry(self):
        self.assertEqual(self.queue(), 'queued')
        self.assertEqual(self.run_plan(), 'issued')
        before = self.rows()
        self.assertEqual(self.store.auth(self.token), ('cus_Replay', 'sub_Replay'))
        self.assertEqual(before[0][2], hashlib.sha256(self.token.encode()).hexdigest())
        self.assertNotIn(self.token, repr(before))
        self.reopen(self.store.audit_checkpoint())
        self.now += 60
        self.assertEqual(self.run_plan(), 'already_issued')
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.store.audit_checkpoint()[0], 1)
        self.assertEqual(len(self.calls), 14)

    def test_concurrent_attempts_commit_once(self):
        self.queue()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.run_plan(), range(12)))
        self.assertEqual(results.count('issued'), 1)
        self.assertEqual(results.count('already_issued'), 11)
        self.assertEqual(len(self.rows()), 1)
        self.assertEqual(self.store.audit_checkpoint()[0], 1)

    def test_unpaid_or_wrong_identity_refused(self):
        self.queue()
        self.data['session']['payment_status'] = 'unpaid'
        with self.assertRaises(Denied): self.run_plan()
        self.data['session']['payment_status'] = 'paid'
        other = self.root/'other'
        prepare(other, 'cs_test_Replay', 'cus_Other', 'sub_Replay')
        with self.assertRaises(Denied): self.run_plan(other)
        self.assertEqual(self.rows(), [])

    def test_refund_rechecked_on_retry(self):
        self.queue(); self.run_plan()
        self.data['charge']['amount_refunded'] = 100
        with self.assertRaises(Denied): self.run_plan()
        self.assertEqual(self.store.audit_checkpoint()[0], 1)

    def test_other_plan_cannot_replace_invitation(self):
        self.queue(); self.run_plan()
        other = self.root/'other'
        prepare(other, 'cs_test_Replay', 'cus_Replay', 'sub_Replay')
        before = self.rows()
        with self.assertRaises(Denied): self.run_plan(other)
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.store.audit_checkpoint()[0], 1)

    def test_revoked_or_rotated_cannot_be_reissued(self):
        self.queue(); self.run_plan()
        self.store.rotate('sub_Replay', 86400)
        with self.assertRaises(Denied): self.run_plan()
        self.store.revoke('sub_Replay')
        with self.assertRaises(Denied): self.run_plan()
        self.assertEqual(self.store.audit_checkpoint()[0], 3)

    def test_expired_invitation_cannot_be_reissued(self):
        self.queue(); self.run_plan()
        before = self.rows()
        self.now += 86400
        with self.assertRaises(Denied): self.run_plan()
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.store.audit_checkpoint()[0], 1)

    def test_audit_failure_rolls_back_then_retry_succeeds(self):
        self.queue()
        with patch.object(self.audit, 'append', side_effect=AuditError('fixture')):
            with self.assertRaises(AuditError): self.run_plan()
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.run_plan(), 'issued')
        self.assertEqual(self.store.audit_checkpoint()[0], 1)

    def test_transport_failure_then_retry(self):
        self.queue()
        def fail(*args): raise Unavailable('fixture')
        with self.assertRaises(Unavailable):
            process(self.inbox, self.store, self.path, fail, 'price_Replay', 'prod_Replay')
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.run_plan(), 'issued')

    def test_private_plan_and_required_checkpoint(self):
        self.queue()
        with self.assertRaises(FileExistsError):
            prepare(self.path, 'cs_test_Replay', 'cus_Replay', 'sub_Replay')
        self.store = Invitations(self.store.path, lambda: self.now, audit=self.audit)
        with self.assertRaises(Denied): self.run_plan()
        self.assertEqual(self.calls, [])
        self.reopen(self.store.audit_checkpoint())
        self.path.chmod(0o644)
        import os
        if os.name == 'posix':
            with self.assertRaises(ValueError): self.run_plan()
            self.assertEqual(self.calls, [])
