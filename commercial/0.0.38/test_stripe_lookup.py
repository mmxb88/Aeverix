import copy,time,unittest,hashlib,secrets
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from server.beta import Beta,Denied
from server.stripe_lookup import StripeLookup,StripeTestGET,Unavailable

# Synthetic identifiers and times; structure derived from sandbox API readbacks.
def fixture(now):
    price=dict(id='price_test',product='prod_test',livemode=False,unit_amount=1900,currency='usd',type='recurring',recurring=dict(interval='month',interval_count=1,usage_type='licensed'))
    def listing(x):return dict(object='list',has_more=False,data=[x])
    return {
    '/v1/subscriptions/sub_test':dict(object='subscription',id='sub_test',customer='cus_test',livemode=False,status='active',pause_collection=None,collection_method='charge_automatically',currency='usd',latest_invoice='in_test',items=listing(dict(object='subscription_item',id='si_test',subscription='sub_test',quantity=1,price=price,current_period_start=now-100,current_period_end=now+3600))),
    '/v1/invoices/in_test':dict(object='invoice',id='in_test',customer='cus_test',livemode=False,status='paid',currency='usd',amount_paid=1900,amount_due=1900,amount_remaining=0,total=1900,post_payment_credit_notes_amount=0,pre_payment_credit_notes_amount=0,parent=dict(type='subscription_details',subscription_details=dict(subscription='sub_test')),lines=listing(dict(object='line_item',invoice='in_test',livemode=False,amount=1900,currency='usd',quantity=1,discount_amounts=[],pretax_credit_amounts=[],taxes=[],parent=dict(type='subscription_item_details',subscription_item_details=dict(subscription='sub_test',subscription_item='si_test',proration=False)),pricing=dict(type='price_details',price_details=dict(price='price_test',product='prod_test')),period=dict(start=now-100,end=now+3600)))),
    '/v1/invoice_payments':listing(dict(object='invoice_payment',invoice='in_test',livemode=False,status='paid',currency='usd',amount_paid=1900,amount_requested=1900,payment=dict(type='payment_intent',payment_intent='pi_test'))),
    '/v1/payment_intents/pi_test':dict(object='payment_intent',id='pi_test',customer='cus_test',livemode=False,status='succeeded',amount=1900,amount_received=1900,currency='usd',latest_charge='ch_test'),
    '/v1/charges/ch_test':dict(object='charge',id='ch_test',customer='cus_test',payment_intent='pi_test',livemode=False,status='succeeded',paid=True,captured=True,amount=1900,amount_captured=1900,currency='usd',amount_refunded=0,refunded=False,disputed=False,dispute=None,payment_method_details=dict(type='card'))}

class StripeTests(unittest.TestCase):
    def setUp(self):
        self.now=int(time.time());self.data=fixture(self.now);self.calls=[]
        def get(path,q,timeout):
            self.calls.append((path,q));self.assertGreater(timeout,0);self.assertLessEqual(timeout,2);return self.data[path]
        self.lookup=StripeLookup(get,'price_test','prod_test',clock=lambda:self.now)
    def test_positive(self):
        e=self.lookup('cus_test','sub_test');self.assertTrue(e.complete);self.assertEqual(e.paid_through,self.now+3600);self.assertEqual(len(self.calls),5);self.assertEqual(self.calls[2][1],{'invoice':'in_test','limit':2})
    def test_denials(self):
        cases=[(0,('status',),'past_due'),(0,('livemode',),True),(0,('customer',),'cus_other'),(0,('pause_collection',),{}),(0,('items','has_more'),True),(0,('items','data',0,'quantity'),True),(0,('items','data',0,'price','id'),'price_other'),(0,('items','data',0,'current_period_end'),self.now),(1,('parent','subscription_details','subscription'),'sub_other'),(1,('lines','data',0,'period','end'),self.now+1),(1,('lines','data',0,'parent','subscription_item_details','proration'),True),(1,('post_payment_credit_notes_amount',),1),(1,('amount_remaining',),1),(1,('lines','has_more'),True),(2,('has_more',),True),(2,('data',0,'amount_paid'),0),(2,('data',0,'payment','type'),'payment_record'),(3,('status',),'processing'),(3,('amount_received',),1800),(4,('amount_refunded',),100),(4,('refunded',),True),(4,('disputed',),True),(4,('dispute',),'dp_test'),(4,('captured',),False),(4,('payment_intent',),'pi_other'),(4,('livemode',),True),(4,('payment_method_details','type'),'customer_balance')]
        keys=list(self.data)
        for ix,path,value in cases:
            with self.subTest(ix=ix,path=path):
                self.data=fixture(self.now);x=self.data[keys[ix]]
                for k in path[:-1]:x=x[k]
                x[path[-1]]=value
                with self.assertRaises(Denied):self.lookup('cus_test','sub_test')
    def test_missing_fields(self):
        for key in ('amount_refunded','refunded','disputed','dispute','livemode'):
            self.data=fixture(self.now);del self.data['/v1/charges/ch_test'][key]
            with self.assertRaises(Denied):self.lookup('cus_test','sub_test')
    def test_issue_then_refund(self):
        archive=Path(__file__).with_name('professional-original.zip').read_bytes();token=secrets.token_urlsafe(32);b=Beta(Ed25519PrivateKey.generate(),'price_test',[(hashlib.sha256(token.encode()).hexdigest(),'cus_test','sub_test')],self.lookup,archive,hashlib.sha256(archive).hexdigest(),lambda:self.now)
        l=b.issue('cus_test','sub_test');self.assertEqual(b.download('cus_test','sub_test',l),archive)
        self.data['/v1/charges/ch_test']['amount_refunded']=100
        with self.assertRaises(Denied):b.download('cus_test','sub_test',l)
        with self.assertRaises(Denied):b.issue('cus_test','sub_test')
    def test_transport_guard(self):
        for k in ('','sk_live_example','rk_live_example','pk_test_example','sk_test_example\n'):
            with self.assertRaises(ValueError):StripeTestGET(k)
        g=StripeTestGET('sk_test_synthetic')
        for p in ('https://example.com','/v1/customers','/v1/charges/ch_test/../x'):
            with self.assertRaises(Unavailable):g(p,{},1)
    def test_backend_failure(self):
        def unavailable(*a):raise Unavailable()
        with self.assertRaises(Unavailable):StripeLookup(unavailable,'price_test','prod_test')('cus_test','sub_test')
if __name__=='__main__':unittest.main()
