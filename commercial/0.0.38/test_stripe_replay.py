"""Sanitized field projection of an observed sandbox transaction; offline only."""
import argparse
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from server.acceptance import exercise
from server.beta import Denied

ROOT = Path(__file__).resolve().parent
# Fixed replay clock in the observed paid period, never a live entitlement check.
OBSERVED = 1795943706

class StripeReplayTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'fixtures/stripe-sandbox-replay.json').read_text())
        self.args = argparse.Namespace(session='cs_test_Replay', customer='cus_Replay',
            subscription='sub_Replay', price='price_Replay', product='prod_Replay',
            stripe_version='2026-09-30.preview', archive=ROOT/'professional-original.zip')
        self.calls = []

    def factory(self, key, version):
        paths = {
            '/v1/checkout/sessions/cs_test_Replay': ('session', {}),
            '/v1/checkout/sessions/cs_test_Replay/line_items': ('items', {'limit':2}),
            '/v1/subscriptions/sub_Replay': ('subscription', {}),
            '/v1/invoices/in_CheckoutReplay': ('invoice', {}),
            '/v1/invoice_payments': ('payments', {'invoice':'in_CheckoutReplay','limit':2}),
            '/v1/payment_intents/pi_Replay': ('intent', {}),
            '/v1/charges/ch_Replay': ('charge', {})}
        self.assertEqual(version, '2026-09-30.preview')
        def get(path, query, timeout):
            name, expected = paths[path]
            self.assertEqual(query, expected)
            self.assertGreater(timeout, 0)
            self.calls.append(name)
            return copy.deepcopy(self.data[name])
        return get

    def run_replay(self, now=OBSERVED):
        with patch('time.time', return_value=now):
            return exercise(self.args, {'AEVRIX_STRIPE_TEST_KEY':'rk_test_replay'}, self.factory)

    def test_observed_schema_full_workflow(self):
        report = self.run_replay()
        self.assertEqual(report['status'], 'ok')
        self.assertEqual(report['transport'], 'injected_test')
        self.assertEqual(report['stripe_get_calls'], 17)
        self.assertEqual(self.calls, ['session','items'] + ['subscription','invoice','payments','intent','charge']*3)
        self.assertEqual(len(report['checks']), 6)
        self.assertNotIn('Replay', json.dumps(report))

    def test_expired_period_refused(self):
        with self.assertRaises(Denied):
            self.run_replay(self.data['subscription']['items']['data'][0]['current_period_end'])

    def test_refund_and_dispute_mutations(self):
        original = copy.deepcopy(self.data['charge'])
        for field, value in [('amount_refunded',100),('disputed',True),('livemode',True)]:
            with self.subTest(field=field):
                self.data['charge'] = dict(original, **{field:value})
                with self.assertRaises(Denied): self.run_replay()

    def test_missing_or_mismatched_invoice(self):
        with self.subTest('missing'):
            original=self.data['invoice'].pop('post_payment_credit_notes_amount')
            with self.assertRaises(Denied): self.run_replay()
            self.data['invoice']['post_payment_credit_notes_amount']=original
        with self.subTest('mismatch'):
            self.data['session']['invoice']='in_DifferentReplay'
            with self.assertRaises(Denied): self.run_replay()
