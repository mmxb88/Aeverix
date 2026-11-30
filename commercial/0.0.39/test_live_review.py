import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import LicenseError, validate_trust
from server.beta import Beta, Denied, Evidence
from server.live_review import review, FIELDS
from server.stripe_lookup import StripeLookup, StripeTestGET
from test_webhooks import NOW


def live_flags(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'livemode': obj[k] = True
            else: live_flags(v)
    elif isinstance(obj, list):
        for v in obj: live_flags(v)


class LiveReviewTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = {k:v for k,v in json.loads((Path(__file__).parent/'fixtures'/'stripe-sandbox-replay.json').read_text()).items() if k in FIELDS}
        self.data = copy.deepcopy(self.sandbox)
        live_flags(self.data)
        self.kw = dict(customer='cus_Replay', subscription='sub_Replay', price='price_Replay',
                       product='prod_Replay', observed_at=NOW)

    def run_review(self, **kwargs):
        return review(self.data, **dict(self.kw, **kwargs))

    def test_live_review_offline_no_mutation(self):
        before = copy.deepcopy(self.data)
        with patch('urllib.request.build_opener', side_effect=AssertionError('network forbidden')):
            self.assertEqual(self.run_review(), 'live_snapshot_review_passed')
        self.assertEqual(self.data, before)

    def test_reject_sandbox_and_mixed_modes(self):
        with self.assertRaises(Denied): review(self.sandbox, **self.kw)
        locations = [('subscription',), ('subscription','items','data',0,'price'), ('invoice',),
                     ('invoice','lines','data',0), ('payments','data',0), ('intent',), ('charge',)]
        for path in locations:
            for bad in (False, 1, None):
                data = copy.deepcopy(self.data); node = data
                for key in path: node = node[key]
                node['livemode'] = bad
                with self.subTest(path=path, bad=bad), self.assertRaises(Denied): review(data, **self.kw)

    def test_tax_discount_price_currency_denied(self):
        for path, bad in [(('invoice','total'),2000), (('invoice','lines','data',0,'taxes'),[{'amount':100}]),
                          (('invoice','lines','data',0,'discount_amounts'),[{'amount':100}]),
                          (('subscription','items','data',0,'price','unit_amount'),2000),
                          (('charge','currency'),'cad')]:
            data=copy.deepcopy(self.data); node=data
            for key in path[:-1]: node=node[key]
            node[path[-1]]=bad
            with self.subTest(path=path), self.assertRaises(Denied): review(data, **self.kw)

    def test_unpaid_refunded_disputed_denied(self):
        for section, key, bad in [('invoice','status','open'),('charge','amount_refunded',1),
                                  ('charge','disputed',True),('intent','status','processing')]:
            data=copy.deepcopy(self.data); data[section][key]=bad
            with self.subTest(key=key), self.assertRaises(Denied): review(data, **self.kw)

    def test_identity_and_period_denied(self):
        for kw in ({'customer':'cus_Other'}, {'subscription':'sub_Other'}, {'price':'price_Other'},
                   {'product':'prod_Other'}, {'observed_at':1}, {'observed_at':True}):
            with self.subTest(kw=kw), self.assertRaises(Denied): self.run_review(**kw)
        self.data['subscription']['latest_invoice']='in_Other'
        with self.assertRaises(Denied): self.run_review()

    def test_sandbox_lookup_never_accepts_live(self):
        def get(path, query, timeout):
            return self.data[{'/v1/subscriptions/sub_Replay':'subscription'}[path]]
        with self.assertRaises(Denied): StripeLookup(get,'price_Replay','prod_Replay',clock=lambda:NOW)('cus_Replay','sub_Replay')
        with self.assertRaises(ValueError): StripeTestGET('rk_live_fixture')

    def test_sandbox_signer_and_verifier_reject_live(self):
        import hashlib
        raw=b'synthetic'
        e=Evidence('cus_Replay','sub_Replay','in_Replay','price_Replay',True,True,True,True,False,False,NOW-1,NOW+100,NOW)
        beta=Beta(Ed25519PrivateKey.generate(),'price_Replay', [('a'*64,'cus_Replay','sub_Replay')],
                  lambda c,s:e,raw,hashlib.sha256(raw).hexdigest(),clock=lambda:NOW)
        with self.assertRaises(Denied): beta.issue('cus_Replay','sub_Replay')
        trust=beta.trust('cus_Replay','sub_Replay'); trust['live_mode']=True
        with self.assertRaises(LicenseError): validate_trust(trust)

    def test_incomplete_or_wrong_payment_link_denied(self):
        missing=copy.deepcopy(self.data); del missing['payments']
        with self.assertRaises(Denied): review(missing, **self.kw)
        self.data['payments']['data'][0]['payment']['payment_intent']='pi_Other'
        with self.assertRaises(Denied): self.run_review()
