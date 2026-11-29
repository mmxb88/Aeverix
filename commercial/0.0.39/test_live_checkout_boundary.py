import copy
import unittest
from server.beta import Denied
from live_checkout_boundary import route_purchase

class LiveCheckoutBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.sid='cs_live_fixture'
        self.c=dict(signature_verified=True,api_account='acct_TaskoraFixture',
              expected_account='acct_TaskoraFixture',price='price_Aevrix',product='prod_Aevrix',
              customer='cus_bound',subscription='sub_bound')
        self.event=dict(id='evt_fixture',object='event',type='checkout.session.completed',livemode=True,
             data=dict(object=dict(object='checkout.session',id=self.sid)))
        self.session=dict(id=self.sid,object='checkout.session',livemode=True,mode='subscription',
             status='complete',payment_status='paid',currency='usd',amount_subtotal=1900,
             customer='cus_bound',subscription='sub_bound')
        self.item=dict(object='item',quantity=1,currency='usd',amount_subtotal=1900,amount_discount=0,
             price=dict(object='price',id='price_Aevrix',product='prod_Aevrix',livemode=True,
                  type='recurring',currency='usd',unit_amount=1900,
                  recurring=dict(interval='month',interval_count=1,usage_type='licensed')))
        self.lines=dict(object='list',has_more=False,data=[self.item])
    def call(self,**config):
        return route_purchase(self.event,self.session,self.lines,**dict(self.c,**config))
    def test_expected_product(self):
        result=self.call()
        self.assertEqual((result.session,result.customer,result.subscription),(self.sid,'cus_bound','sub_bound'))
    def test_same_account_other_taskora_product_and_price(self):
        self.item['price'].update(id='price_Other',product='prod_Other')
        with self.assertRaises(Denied): self.call()
    def test_same_price_wrong_product_and_correct_product_wrong_price(self):
        original=copy.deepcopy(self.item['price'])
        for k,value in [('product','prod_Other'),('id','price_Other')]:
            self.item['price']=dict(original,**{k:value})
            with self.assertRaises(Denied): self.call()
    def test_no_signature_or_wrong_account(self):
        for c in [dict(signature_verified=False),dict(signature_verified=1),dict(api_account='acct_Other')]:
            with self.assertRaises(Denied): self.call(**c)
        self.event['account']='acct_Other'
        with self.assertRaises(Denied): self.call()
    def test_sandbox_unpaid_or_wrong_binding(self):
        baseline=dict(self.session)
        for k,v in [('livemode',False),('payment_status','unpaid'),('customer','cus_other'),
                    ('subscription','sub_other'),('amount_subtotal',1999)]:
            self.session=dict(baseline,**{k:v})
            with self.assertRaises(Denied): self.call()
        self.session=baseline; self.event['livemode']=False
        with self.assertRaises(Denied): self.call()
    def test_incomplete_or_multiple_products(self):
        self.lines['has_more']=True
        with self.assertRaises(Denied): self.call()
        self.lines['has_more']=False;self.lines['data']=[self.item,self.item]
        with self.assertRaises(Denied): self.call()
    def test_event_must_bind_same_session(self):
        self.event['data']['object']['id']='cs_live_other'
        with self.assertRaises(Denied): self.call()
