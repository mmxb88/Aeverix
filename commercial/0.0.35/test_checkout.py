import copy, hashlib, tempfile, time, unittest, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from server.checkout import fulfill
from server.invitations import Invitations
from server.beta import Beta, Denied
from server.stripe_lookup import StripeLookup, StripeTestGET, Unavailable
from test_stripe_lookup import fixture

class CheckoutTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.now=int(time.time()); self.store=Invitations.create(Path(self.temp.name)/'inv.db',lambda:self.now)
        self.session='cs_test_fixture'; self.path='/v1/checkout/sessions/'+self.session
        self.data=fixture(self.now); price=self.data['/v1/subscriptions/sub_test']['items']['data'][0]['price']
        self.data[self.path]=dict(object='checkout.session',id=self.session,livemode=False,mode='subscription',status='complete',payment_status='paid',customer='cus_test',subscription='sub_test',currency='usd',amount_subtotal=1900,amount_total=1900,invoice='in_test',total_details=dict(amount_discount=0,amount_shipping=0,amount_tax=0))
        self.data[self.path+'/line_items']=dict(object='list',has_more=False,data=[dict(object='item',quantity=1,currency='usd',amount_discount=0,amount_tax=0,amount_subtotal=1900,amount_total=1900,price=copy.deepcopy(price))])
        self.calls=[]
    def get(self,path,q,timeout):
        self.calls.append(path); self.assertGreater(timeout,0);self.assertLessEqual(timeout,2)
        return self.data[path]
    def issue(self): return fulfill(self.get,self.store,self.session,'cus_test','sub_test','price_test','prod_test')
    def test_positive_and_refund(self):
        token=self.issue(); self.assertEqual(len(self.calls),7); self.assertEqual(self.store.auth(token),('cus_test','sub_test'))
        archive=Path(__file__).with_name('professional-original.zip').read_bytes()
        b=Beta(Ed25519PrivateKey.generate(),'price_test',[],StripeLookup(self.get,'price_test','prod_test',clock=lambda:self.now),archive,hashlib.sha256(archive).hexdigest(),lambda:self.now,registry=self.store)
        lic=b.issue(*b.auth(token)); self.assertEqual(b.download(*b.auth(token),lic),archive)
        self.data['/v1/charges/ch_test']['amount_refunded']=100
        with self.assertRaises(Denied): b.issue(*b.auth(token))
        with self.assertRaises(Denied): b.download(*b.auth(token),lic)
    def test_session_mutations(self):
        original=copy.deepcopy(self.data)
        for k,v in [('livemode',True),('status','open'),('payment_status','unpaid'),('mode','payment'),('customer','cus_other'),('subscription','sub_other'),('amount_total',1800),('currency','cad'),('invoice','in_other'),('amount_subtotal',2000),('id','cs_test_other')]:
            with self.subTest(k=k):
                self.data=copy.deepcopy(original); self.data[self.path][k]=v
                with self.assertRaises(Denied):self.issue()
        self.data=original; self.assertTrue(self.issue())
    def test_line_mutations(self):
        original=copy.deepcopy(self.data)
        for k,v in [('quantity',True),('quantity',2),('amount_tax',1),('amount_discount',1),('currency','cad')]:
            self.data=copy.deepcopy(original); self.data[self.path+'/line_items']['data'][0][k]=v
            with self.assertRaises(Denied): self.issue()
        self.data=copy.deepcopy(original); self.data[self.path+'/line_items']['has_more']=True
        with self.assertRaises(Denied):self.issue()
        self.data=copy.deepcopy(original); self.data[self.path+'/line_items']['data'][0]['price']['id']='price_other'
        with self.assertRaises(Denied):self.issue()
        self.data=original; self.assertTrue(self.issue())
    def test_replay_revoked(self):
        token=self.issue()
        with self.assertRaises(Exception):self.issue()
        self.assertEqual(self.store.auth(token),('cus_test','sub_test'))
        self.store.revoke('sub_test')
        with self.assertRaises(Exception):self.issue()
        with self.assertRaises(Denied):self.store.auth(token)
    def test_concurrent(self):
        def attempt(_):
            try:return self.issue()
            except Exception:return None
        with ThreadPoolExecutor(max_workers=8) as pool: tokens=list(pool.map(attempt,range(16)))
        self.assertEqual(sum(x is not None for x in tokens),1)
    def test_unavailable(self):
        def fail(*args):raise Unavailable()
        with self.assertRaises(Unavailable):fulfill(fail,self.store,self.session,'cus_test','sub_test','price_test','prod_test')
        self.assertTrue(self.issue())
    def test_live_and_path_refusal(self):
        for s in ['cs_live_fixture','cs_test_x/line_items','cs_test_../x']:
            with self.assertRaises(Denied):fulfill(self.get,self.store,s,'cus_test','sub_test','price_test','prod_test')
        self.assertEqual(self.calls,[])
        g=StripeTestGET('rk_test_synthetic')
        for path in ['/v1/checkout/sessions/cs_live_x','/v1/checkout/sessions/cs_test_x/../y']:
            with self.assertRaises(Unavailable):g(path,{},1)
    def test_missing_fields(self):
        for field in ['invoice','total_details','payment_status']:
            old=self.data[self.path].pop(field)
            with self.assertRaises(Denied):self.issue()
            self.data[self.path][field]=old
        self.assertTrue(self.issue())
    def test_checkout_to_http_activation_and_download(self):
        import json, threading, urllib.request, urllib.error
        from activate import activate
        from server.beta import make_server
        token=self.issue()
        archive=Path(__file__).with_name('professional-original.zip').read_bytes()
        b=Beta(Ed25519PrivateKey.generate(),'price_test',[],StripeLookup(self.get,'price_test','prod_test',clock=lambda:self.now),archive,hashlib.sha256(archive).hexdigest(),lambda:self.now,registry=self.store)
        with make_server(b) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                url=f'http://127.0.0.1:{server.server_port}'
                trust=Path(self.temp.name)/'trust.json'; out=Path(self.temp.name)/'license.txt'
                trust.write_text(json.dumps(b.trust('cus_test','sub_test')))
                activate(url+'/v1/license',token,trust,out)
                license=out.read_text().strip()
                req=urllib.request.Request(url+'/v1/download',headers={'Authorization':'Bearer '+token,'X-Aevrix-License':license})
                with urllib.request.urlopen(req,timeout=3) as response:
                    self.assertEqual(response.read(),archive)
                    self.assertEqual(response.headers['X-Archive-SHA256'],hashlib.sha256(archive).hexdigest())
                self.data['/v1/charges/ch_test']['amount_refunded']=100
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(req,timeout=3)
                self.assertEqual(e.exception.code,403); e.exception.close()
            finally:
                server.shutdown(); thread.join(timeout=3)
