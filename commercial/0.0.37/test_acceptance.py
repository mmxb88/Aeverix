import argparse
import contextlib
import io
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from server.acceptance import exercise, main
from server.beta import Denied
from server.stripe_lookup import Unavailable
from test_stripe_lookup import fixture


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.args = argparse.Namespace(session='cs_test_fixture', customer='cus_test',
            subscription='sub_test', price='price_test', product='prod_test',
            stripe_version='2026-09-30.preview', archive=Path(__file__).with_name('professional-original.zip'))
        self.env = {'AEVRIX_STRIPE_TEST_KEY':'rk_test_synthetic'}
        self.data = fixture(int(time.time()))
        price = self.data['/v1/subscriptions/sub_test']['items']['data'][0]['price']
        self.path = '/v1/checkout/sessions/cs_test_fixture'
        self.data[self.path] = dict(object='checkout.session', id=self.args.session, livemode=False,
            mode='subscription', status='complete', payment_status='paid', customer='cus_test',
            subscription='sub_test', currency='usd', amount_subtotal=1900, amount_total=1900,
            invoice='in_test', total_details=dict(amount_discount=0,amount_shipping=0,amount_tax=0))
        self.data[self.path+'/line_items'] = dict(object='list',has_more=False,data=[dict(object='item',
            quantity=1,currency='usd',amount_discount=0,amount_tax=0,amount_subtotal=1900,amount_total=1900,price=price)])
        self.calls = []
    def factory(self, key, version):
        def get(path, query, timeout):
            self.calls.append(path)
            return self.data[path]
        return get
    def run_acceptance(self):
        return exercise(self.args,self.env,self.factory)
    def test_full_ephemeral_workflow(self):
        with tempfile.TemporaryDirectory() as parent, patch('tempfile.tempdir',parent):
            result=self.run_acceptance()
            self.assertEqual(list(Path(parent).iterdir()),[])
        self.assertEqual(result['status'],'ok')
        self.assertEqual(result['transport'],'injected_test')
        self.assertEqual(result['stripe_get_calls'],17)
        self.assertEqual(len(result['checks']),6)
        self.assertNotIn('cus_test',str(result))
        self.assertNotIn('rk_test',str(result))
    def test_invalid_keys_no_reads(self):
        for key in ('','sk_test_bad','rk_live_bad','rk_test_'):
            self.env['AEVRIX_STRIPE_TEST_KEY']=key
            with self.assertRaises(ValueError): self.run_acceptance()
        self.assertEqual(self.calls,[])
    def test_unpaid_or_refunded(self):
        self.data[self.path]['payment_status']='unpaid'
        with self.assertRaises(Denied): self.run_acceptance()
        self.data[self.path]['payment_status']='paid'
        self.data['/v1/charges/ch_test']['amount_refunded']=100
        with self.assertRaises(Denied): self.run_acceptance()
    def test_archive_pin_before_network(self):
        with tempfile.TemporaryDirectory() as root:
            self.args.archive=Path(root)/'bad';self.args.archive.write_bytes(b'invalid')
            with self.assertRaises(ValueError): self.run_acceptance()
        self.assertEqual(self.calls,[])
    def test_transport_failure(self):
        def factory(*_):
            def get(*_): raise Unavailable('private detail')
            return get
        with tempfile.TemporaryDirectory() as parent, patch('tempfile.tempdir',parent):
            with self.assertRaises(Unavailable): exercise(self.args,self.env,factory)
            self.assertEqual(list(Path(parent).iterdir()),[])
    def test_cli_redacts_failure(self):
        out=io.StringIO()
        argv=[]
        for k,v in vars(self.args).items():argv.extend(['--'+k.replace('_','-'),str(v)])
        with patch.dict(os.environ,{'AEVRIX_STRIPE_TEST_KEY':''}),contextlib.redirect_stdout(out):
            self.assertEqual(main(argv),3)
        self.assertIn('not_passed',out.getvalue())
        self.assertNotIn('cus_test',out.getvalue())
