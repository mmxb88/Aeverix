import tempfile
import time
import unittest
from pathlib import Path

from server.beta import Denied
from server.checkout_binding import AuthenticatedBuyer, CheckoutBinding
import test_live_delivery


class CheckoutBindingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'checkout.sqlite'
        self.buyer = AuthenticatedBuyer('a'*64, 'cus_A')
        self.now = int(time.time())
        self.config = dict(authenticate=lambda: self.buyer,price='price_A',
                           product='prod_A',clock=lambda:self.now)
        self.binding = CheckoutBinding.create(self.path, **self.config)
        self.created = []
        self.req = None
        self.extra = {}

    def create(self, req):
        self.created.append(req.nonce)
        self.req = req
        return dict(object='checkout.session',id='cs_live_A',livemode=True,mode='subscription',
                    status='open',customer=req.customer,client_reference_id=req.nonce,expires_at=req.expires_at)

    def paid(self, session):
        self.assertEqual(session, 'cs_live_A')
        return dict(object='checkout.session',id=session,livemode=True,mode='subscription',
                    status='complete',customer='cus_A',client_reference_id=self.req.nonce,
                    expires_at=self.req.expires_at,subscription='sub_A',invoice='in_A',
                    payment_status='paid',currency='usd',amount_total=1900,amount_subtotal=1900,
                    total_details=dict(amount_discount=0,amount_shipping=0,amount_tax=0),
                    customer_details={'email':'ignored@example.invalid'}) | self.extra

    def items(self, session):
        self.assertEqual(session, 'cs_live_A')
        return dict(object='list',has_more=False,data=[dict(object='item',quantity=1,currency='usd',
                    amount_subtotal=1900,amount_total=1900,
                    price=dict(id='price_A',product='prod_A',livemode=True,currency='usd',
                               unit_amount=1900,type='recurring',
                               recurring=dict(interval='month',interval_count=1,usage_type='licensed')))])

    def reopen(self):
        self.binding=CheckoutBinding(self.path,**self.config)

    def finish(self):
        return self.binding.verify_checkout(self.paid,self.items)

    def test_server_intent_reopen_and_repeat_are_idempotent(self):
        first=self.binding.start(self.create)
        self.reopen()
        self.assertEqual(self.binding.start(self.create),first)
        self.assertEqual(len(self.created),1)
        self.assertEqual(len(self.created[0]),64)
        self.assertEqual(self.finish(),('in_A','cus_A','sub_A'))
        self.reopen()
        self.assertEqual(self.finish(),('in_A','cus_A','sub_A'))
        self.assertEqual(self.binding.authorize_delivery('in_A','cus_A','sub_A','price_A'),'a'*64)
        with self.assertRaises(Denied): self.binding.start(self.create)

    def test_provider_timeout_retry_reuses_durable_idempotency_key(self):
        def timeout(req):
            self.create(req)
            raise OSError('synthetic ambiguous post')
        with self.assertRaises(OSError): self.binding.start(timeout)
        self.reopen()
        self.assertEqual(self.binding.start(self.create),'cs_live_A')
        self.assertEqual(self.created,[self.created[0]]*2)

    def test_deny_unverified_buyer_and_duplicate_customer(self):
        right=self.buyer
        self.buyer=True
        with self.assertRaises(Denied): self.binding.start(self.create)
        self.assertEqual(self.created,[])
        self.buyer=right
        self.binding.start(self.create)
        self.buyer=AuthenticatedBuyer('b'*64,'cus_A')
        with self.assertRaises(Denied): self.binding.start(self.create)
        with self.assertRaises(Denied): self.finish()
        self.assertIsNone(self.binding.authorize_delivery('in_A','cus_A','sub_A','price_A'))

    def test_wrong_provider_customer_ref_session_unpaid_and_wrong_price_refused(self):
        self.binding.start(self.create)
        for extra in (dict(customer='cus_B'),dict(client_reference_id='wrong'),
                      dict(id='cs_live_B'),dict(payment_status='unpaid'),dict(livemode=False)):
            self.extra=extra
            with self.assertRaises(Denied): self.finish()
        self.extra={}
        def wrong_price(session):
            result=self.items(session)
            result['data'][0]['price']['id']='price_B'
            return result
        with self.assertRaises(Denied): self.binding.verify_checkout(self.paid,wrong_price)
        self.assertIsNone(self.binding.authorize_delivery('in_A','cus_A','sub_A','price_A'))

    def test_provider_cannot_rebind_after_commit_or_redirect(self):
        self.binding.start(self.create)
        self.finish()
        self.extra={'subscription':'sub_B','invoice':'in_B'}
        with self.assertRaises(Denied): self.finish()
        self.assertIsNone(self.binding.authorize_delivery('in_B','cus_A','sub_B','price_A'))
        self.assertEqual(self.binding.authorize_delivery('in_A','cus_A','sub_A','price_A'),'a'*64)

    def test_expired_ambiguous_intent_does_not_create_again(self):
        def lost(req):
            self.create(req)
            raise OSError()
        with self.assertRaises(OSError): self.binding.start(lost)
        self.now += 3601
        self.reopen()
        with self.assertRaises(Denied): self.binding.start(self.create)
        self.assertEqual(len(self.created),1)

    def test_exact_authorization_into_real_durable_ed25519_delivery(self):
        # Reuse fixture setup without importing its TestCase into discovery.
        from server.live_delivery import LiveDelivery
        from server.live_license import LiveIssuer, verify_live
        tests=test_live_delivery.LiveDeliveryTests()
        tests.setUp()
        self.addCleanup(tests.doCleanups)
        tests.delivery=LiveDelivery(tests.path,issuer=LiveIssuer(**tests.config),
                                    authorize_buyer=self.binding.authorize_delivery)
        self.binding.start(self.create)
        with self.assertRaises(Denied): tests.issue()
        self.finish()
        first=tests.issue()
        self.assertEqual(tests.issue(),first)
        self.assertTrue(verify_live(first['license'],first['trust'])['live_mode'])
        self.assertEqual(tests.rows(),1)
