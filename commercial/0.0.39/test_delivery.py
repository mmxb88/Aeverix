import concurrent.futures
import json
import os
import secrets
import unittest
from unittest.mock import patch

from server.audit import AuditError
from server.beta import Denied
from server.delivery import Claims
from server.fulfillment import prepare
import test_fulfillment


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.f = test_fulfillment.FulfillmentTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.directory = self.f.root/'grants'
        self.directory.mkdir(mode=0o700)
        self.claims = Claims(self.directory, lambda: self.f.now)
        self.cap = self.claims.prepare(self.f.path, 300)
        self.grant = self.directory/self.cap.split('.')[0]

    def claim(self, capability=None):
        return self.claims.claim(self.cap if capability is None else capability, self.f.inbox, self.f.store,
                                 self.f.get, 'price_Replay', 'prod_Replay')

    def test_receipt_and_paid_proof_required(self):
        with self.assertRaises(Denied): self.claim()
        self.assertEqual(self.f.calls, [])
        self.f.queue()
        self.f.data['session']['payment_status'] = 'unpaid'
        with self.assertRaises(Denied): self.claim()
        self.assertEqual(self.f.rows(), [])
        self.f.data['session']['payment_status'] = 'paid'
        self.assertEqual(self.claim(), self.f.token)

    def test_wrong_secret_unknown_and_malformed(self):
        self.f.queue()
        for cap in ('', '../plan', self.cap.split('.')[0]+'.'+secrets.token_urlsafe(32), '0'*64+'.'+self.cap.split('.')[1]):
            with self.assertRaises(Denied): self.claim(cap)
        self.assertEqual(self.f.calls, [])
        self.assertEqual(self.f.rows(), [])

    def test_retry_after_restart_same_token_and_expiry(self):
        self.f.queue()
        self.assertEqual(self.claim(), self.f.token)
        before = self.f.rows()
        self.claims = Claims(self.directory, lambda: self.f.now)
        self.f.reopen(self.f.store.audit_checkpoint())
        self.f.now += 1
        self.assertEqual(self.claim(), self.f.token)
        self.assertEqual(self.f.rows(), before)
        self.assertEqual(self.f.store.audit_checkpoint()[0], 1)
        self.assertNotIn(self.cap.split('.')[1], self.grant.read_text())

    def test_duplicate_grant_cannot_replace_existing(self):
        before = self.grant.read_bytes()
        with self.assertRaises(FileExistsError): self.claims.prepare(self.f.path)
        self.assertEqual(before, self.grant.read_bytes())

    def test_expired_grant_denied_without_reads(self):
        self.f.queue(); self.f.now += 300
        with self.assertRaises(Denied): self.claim()
        self.assertEqual(self.f.calls, [])

    def test_refund_and_revocation(self):
        self.f.queue(); self.claim()
        self.f.data['charge']['amount_refunded'] = 100
        with self.assertRaises(Denied): self.claim()
        self.f.data['charge']['amount_refunded'] = 0
        self.f.store.revoke('sub_Replay')
        with self.assertRaises(Denied): self.claim()

    def test_concurrent_claims_single_invitation(self):
        self.f.queue()
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.claim(), range(12)))
        self.assertEqual(results, [self.f.token]*12)
        self.assertEqual(len(self.f.rows()), 1)
        self.assertEqual(self.f.store.audit_checkpoint()[0], 1)

    def test_grant_expiry_during_processing(self):
        self.f.queue()
        get = self.f.get
        def delayed(*args):
            response = get(*args)
            if args[0].startswith('/v1/charges/'): self.f.now += 300
            return response
        self.f.get = delayed
        with self.assertRaises(Denied): self.claim()
        self.assertEqual(self.f.rows(), [])
        self.assertEqual(self.f.store.audit_checkpoint()[0], 0)

    @unittest.skipUnless(os.name == 'posix', 'POSIX permissions')
    def test_insecure_grant_denied(self):
        self.f.queue(); self.grant.chmod(0o644)
        with self.assertRaises(Denied): self.claim()
        self.assertEqual(self.f.calls, [])

    def test_audit_failure_never_returns_token(self):
        self.f.queue()
        with patch.object(self.f.audit, 'append', side_effect=AuditError('fixture')):
            with self.assertRaises(AuditError): self.claim()
        self.assertEqual(self.f.rows(), [])
        self.assertEqual(self.claim(), self.f.token)
