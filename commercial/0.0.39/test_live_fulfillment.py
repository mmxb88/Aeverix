import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from server.beta import Denied
from server.live_license import LiveIssuer, verify_live, _public_hex
from server.live_fulfillment import issue_from_receipt
from server.live_transport import LiveUnavailable
from server.live_webhooks import LiveInbox
from test_live_license import fixture
from test_live_webhooks import OPTIONS, event, signed, NOW


class LiveFulfillmentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.inbox = LiveInbox.create(Path(tmp.name)/'live.db', **OPTIONS)
        self.data = fixture(int(time.time()))
        self.calls = []
        p = patch('server.live_transport.urllib.request.build_opener')
        build = p.start(); self.addCleanup(p.stop)
        self.opener = build.return_value
        def response(req, timeout):
            path = req.selector.split('?')[0]; self.calls.append(path)
            result = MagicMock(); result.__enter__.return_value.status = 200
            result.__enter__.return_value.read.return_value = json.dumps(self.data[path]).encode()
            return result
        self.opener.open.side_effect = response
        self.issuer = LiveIssuer(signing_key=Ed25519PrivateKey.generate(),
            sandbox_public_key_hex=_public_hex(Ed25519PrivateKey.generate()),
            stripe_key='rk_live_fixture', stripe_version='2026-09-30.preview',
            price='price_A', product='prod_A')
        self.kw = dict(invoice='in_A', customer='cus_A', subscription='sub_A', ownership_confirmed=True)

    def receive(self, oid='in_A', eid='evt_A', kind='invoice.paid'):
        return self.inbox.receive(*signed(event(kind, eid, oid)), now=NOW)

    def issue(self, **kw):
        return issue_from_receipt(self.inbox, self.issuer, **dict(self.kw, **kw))

    def test_paid_invoice_receipt_to_verified_live_bundle(self):
        self.receive(); bundle = self.issue()
        self.assertEqual(set(bundle), {'license', 'trust'})
        self.assertIs(verify_live(bundle['license'], bundle['trust'])['live_mode'], True)
        self.assertEqual(len(self.calls), 5)

    def test_missing_or_checkout_only_receipt_refused_before_network(self):
        with self.assertRaises(Denied): self.issue()
        self.receive('cs_live_A', kind='checkout.session.completed')
        with self.assertRaises(Denied): self.issue()
        self.assertEqual(self.calls, [])

    def test_ownership_and_identity_guards(self):
        self.receive()
        for kw in ({'ownership_confirmed': False}, {'ownership_confirmed': 1}, {'invoice': 'cs_live_A'}, {'customer': 'bad'}, {'subscription': 'bad'}):
            with self.assertRaises(Denied): self.issue(**kw)
        self.assertEqual(self.calls, [])
        with self.assertRaises(Denied): self.issue(customer='cus_B')

    def test_receipt_must_match_current_invoice(self):
        self.receive('in_Old')
        with self.assertRaises(Denied): self.issue(invoice='in_Old')
        self.assertEqual(len(self.calls), 5)

    def test_repeat_rechecks_refund_and_unpaid(self):
        self.receive(); self.issue()
        self.assertEqual(self.receive(), 'duplicate')
        self.data['/v1/charges/ch_A']['amount_refunded'] = 1
        with self.assertRaises(Denied): self.issue()
        self.data['/v1/charges/ch_A']['amount_refunded'] = 0
        self.data['/v1/invoices/in_A']['status'] = 'open'
        with self.assertRaises(Denied): self.issue()

    def test_price_policy_mismatch(self):
        self.receive(); self.issuer.price = 'price_B'
        with self.assertRaises(Denied): self.issue()
        self.assertEqual(self.calls, [])

    def test_network_failure_then_safe_retry(self):
        self.receive(); original = self.opener.open.side_effect
        self.opener.open.side_effect = OSError('fixture')
        with self.assertRaises(LiveUnavailable): self.issue()
        self.opener.open.side_effect = original
        self.assertIs(verify_live(**{'token': self.issue()['license'], 'config': self.issuer.trust('cus_A','sub_A')})['live_mode'], True)

    def test_reopened_receipt_and_renewal(self):
        self.receive(); first = self.issue()
        self.inbox = LiveInbox(self.inbox.path, **OPTIONS)
        self.receive('in_B', 'evt_B')
        self.data['/v1/subscriptions/sub_A']['latest_invoice'] = 'in_B'
        invoice = self.data.pop('/v1/invoices/in_A'); invoice['id'] = 'in_B'; invoice['lines']['data'][0]['invoice'] = 'in_B'
        self.data['/v1/invoices/in_B'] = invoice
        self.data['/v1/invoice_payments']['data'][0]['invoice'] = 'in_B'
        with self.assertRaises(Denied): self.issue()
        second = self.issue(invoice='in_B')
        self.assertEqual(first['trust'], second['trust'])
        self.assertTrue(verify_live(second['license'], second['trust']))
