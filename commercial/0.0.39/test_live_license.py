import json
import time
import unittest
from dataclasses import replace
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import LicenseError, verify, DOMAIN, decode_segment
from server.beta import Denied, b64
from server.live_license import LiveIssuer, verify_live, _public_hex
from server.live_transport import LiveUnavailable


def fixture(now):
    price = dict(id='price_A', product='prod_A', livemode=True, unit_amount=1900, currency='usd', type='recurring', recurring=dict(interval='month', interval_count=1, usage_type='licensed'))
    def listing(x): return dict(object='list', has_more=False, data=[x])
    return {
        '/v1/subscriptions/sub_A': dict(object='subscription', id='sub_A', customer='cus_A', livemode=True, status='active', pause_collection=None, collection_method='charge_automatically', currency='usd', latest_invoice='in_A', items=listing(dict(object='subscription_item', id='si_A', subscription='sub_A', quantity=1, price=price, current_period_start=now-100, current_period_end=now+3600))),
        '/v1/invoices/in_A': dict(object='invoice', id='in_A', customer='cus_A', livemode=True, status='paid', currency='usd', amount_paid=1900, amount_due=1900, amount_remaining=0, total=1900, post_payment_credit_notes_amount=0, pre_payment_credit_notes_amount=0, parent=dict(type='subscription_details', subscription_details=dict(subscription='sub_A')), lines=listing(dict(object='line_item', invoice='in_A', livemode=True, amount=1900, currency='usd', quantity=1, discount_amounts=[], pretax_credit_amounts=[], taxes=[], parent=dict(type='subscription_item_details', subscription_item_details=dict(subscription='sub_A', subscription_item='si_A', proration=False)), pricing=dict(type='price_details', price_details=dict(price='price_A', product='prod_A')), period=dict(start=now-100, end=now+3600)))),
        '/v1/invoice_payments': listing(dict(object='invoice_payment', invoice='in_A', livemode=True, status='paid', currency='usd', amount_paid=1900, amount_requested=1900, payment=dict(type='payment_intent', payment_intent='pi_A'))),
        '/v1/payment_intents/pi_A': dict(object='payment_intent', id='pi_A', customer='cus_A', livemode=True, status='succeeded', amount=1900, amount_received=1900, currency='usd', latest_charge='ch_A'),
        '/v1/charges/ch_A': dict(object='charge', id='ch_A', customer='cus_A', payment_intent='pi_A', livemode=True, status='succeeded', paid=True, captured=True, amount=1900, amount_captured=1900, currency='usd', amount_refunded=0, refunded=False, disputed=False, dispute=None, payment_method_details=dict(type='card'))}


class LiveLicenseTests(unittest.TestCase):
    def setUp(self):
        self.now = int(time.time())
        self.data = fixture(self.now)
        self.key = Ed25519PrivateKey.generate()
        self.sandbox = Ed25519PrivateKey.generate()
        self.kw = dict(signing_key=self.key, sandbox_public_key_hex=_public_hex(self.sandbox), stripe_key='rk_live_fixture', stripe_version='2026-09-30.preview', price='price_A', product='prod_A')
        p = patch('server.live_transport.urllib.request.build_opener')
        self.build = p.start()
        self.addCleanup(p.stop)
        self.calls = []
        def reply(req, timeout):
            from unittest.mock import MagicMock
            path = req.selector.split('?')[0]
            self.calls.append(path)
            self.assertEqual(req.get_method(), 'GET')
            response = MagicMock()
            response.__enter__.return_value.status = 200
            response.__enter__.return_value.read.return_value = json.dumps(self.data[path]).encode()
            return response
        self.build.return_value.open.side_effect = reply
        self.issuer = LiveIssuer(**self.kw)
        self.trust = self.issuer.trust('cus_A', 'sub_A')

    def issue(self): return self.issuer.issue('cus_A', 'sub_A')

    def test_paid_live_round_trip(self):
        token = self.issue()
        claims = verify_live(token, self.trust)
        self.assertIs(claims['live_mode'], True)
        self.assertEqual(claims['expires_at'], self.now+3600)
        self.assertEqual(len(self.calls), 5)

    def test_key_separation(self):
        with self.assertRaises(ValueError): LiveIssuer(**dict(self.kw, signing_key=self.sandbox))
        with self.assertRaises(ValueError): LiveIssuer(**dict(self.kw, stripe_key='rk_test_fixture'))

    def test_cross_mode_even_same_public_key(self):
        live = self.issue()
        sandbox_trust = dict(self.trust, live_mode=False)
        with self.assertRaises(LicenseError): verify(live, sandbox_trust)
        with self.assertRaises(LicenseError): verify_live(live, sandbox_trust)
        payload = decode_segment(live.split('.')[0])
        forged_domain = b64(payload)+'.'+b64(self.key.sign(DOMAIN+payload))
        with self.assertRaises(LicenseError): verify_live(forged_domain, self.trust)
        claims = json.loads(payload); claims['live_mode'] = False
        raw = json.dumps(claims, separators=(',', ':')).encode()
        sandbox = b64(raw)+'.'+b64(self.key.sign(DOMAIN+raw))
        self.assertFalse(verify(sandbox, sandbox_trust)['live_mode'])
        with self.assertRaises(LicenseError): verify_live(sandbox, self.trust)

    def test_tamper_expiry_wrong_customer_and_key(self):
        token = self.issue()
        claims = verify_live(token, self.trust)
        with self.assertRaises(LicenseError): verify_live(token, self.trust, claims['expires_at'])
        with self.assertRaises(LicenseError): verify_live(token, dict(self.trust, customer_id='cus_B'))
        with self.assertRaises(LicenseError): verify_live(token, dict(self.trust, public_key_hex=_public_hex(self.sandbox)))
        raw = decode_segment(token.split('.')[0]); sig = token.split('.')[1]
        with self.assertRaises(LicenseError): verify_live(b64(raw+b' ')+'.'+sig, self.trust)

    def test_mixed_mode_and_wrong_price_denied(self):
        for section, key, bad in [('/v1/subscriptions/sub_A','livemode',False),('/v1/invoices/in_A','livemode',1),('/v1/charges/ch_A','livemode',False)]:
            self.data = fixture(self.now); self.data[section][key] = bad
            with self.assertRaises(Denied): self.issue()
        self.data = fixture(self.now)
        self.data['/v1/subscriptions/sub_A']['items']['data'][0]['price']['id'] = 'price_B'
        with self.assertRaises(Denied): self.issue()

    def test_fresh_refund_dispute_unpaid_denial(self):
        self.issue()
        for section, key, value in [('/v1/charges/ch_A','amount_refunded',1),('/v1/charges/ch_A','disputed',True),('/v1/invoices/in_A','status','open')]:
            self.data = fixture(self.now); self.data[section][key] = value
            with self.assertRaises(Denied): self.issue()

    def test_stale_evidence_denied(self):
        e = self.issuer._policy._evaluate('cus_A','sub_A',live_mode=True)
        with patch.object(self.issuer._policy, '_evaluate', return_value=replace(e, observed_at=self.now-301)):
            with self.assertRaises(Denied): self.issue()

    def test_lifetime_cap(self):
        end = self.now+172800
        self.data['/v1/subscriptions/sub_A']['items']['data'][0]['current_period_end'] = end
        self.data['/v1/invoices/in_A']['lines']['data'][0]['period']['end'] = end
        claims = verify_live(self.issue(), self.trust)
        self.assertEqual(claims['expires_at']-claims['issued_at'], 86400)

    def test_network_failure_no_license(self):
        self.build.return_value.open.side_effect = OSError('fixture')
        with self.assertRaises(LiveUnavailable): self.issue()
