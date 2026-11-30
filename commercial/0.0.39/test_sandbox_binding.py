import copy
import io
import json
from unittest.mock import MagicMock, patch
import unittest
import urllib.parse

from server.beta import Denied
from server.checkout_binding import AuthenticatedBuyer, CheckoutBinding
from server.sandbox_binding import SandboxBinding, SandboxBoundClaim
from server.stripe_checkout import StripeSandboxCheckout
from server.webhooks import Inbox
import test_fulfillment


class SandboxBindingTests(unittest.TestCase):
    def setUp(self):
        self.f=test_fulfillment.FulfillmentTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.buyer=AuthenticatedBuyer('a'*64,'cus_Replay')
        self.auth='X'*43
        self.kw=dict(authenticate=lambda:self.buyer,price='price_Replay',product='prod_Replay')
        self.path=self.f.root/'checkout'
        self.binding=SandboxBinding.create(self.path,**self.kw)
        p=patch('server.stripe_checkout.urllib.request.build_opener')
        self.opener=p.start().return_value
        self.addCleanup(p.stop)
        self.opener.open.side_effect=self.response
        self.adapter=StripeSandboxCheckout(key='rk_test_fixture',return_origin='https://sandbox.example.invalid',
                                           allow_create=True,price='price_Replay',product='prod_Replay')
        self.calls=[]
        self.intent={}
        self.binding.start(self.adapter.create)
        self.app=self.build()

    def response(self,request,timeout):
        self.calls.append((request.get_method(),request.full_url))
        session=copy.deepcopy(self.f.data['session'])
        if request.get_method()=='POST':
            self.intent=dict(urllib.parse.parse_qsl(request.data.decode('ascii')))
            session.update(status='open',url='https://checkout.stripe.com/c/pay/cs_test_Replay#Synthetic')
        session.update(client_reference_id=self.intent['client_reference_id'],
                       expires_at=int(self.intent['expires_at']))
        row=session
        if '/line_items?' in request.full_url:
            row=copy.deepcopy(self.f.data['items'])
            row['url']='/v1/checkout/sessions/cs_test_Replay/line_items'
        mock=MagicMock()
        response=mock.__enter__.return_value
        response.status=200
        response.geturl.return_value=request.full_url
        response.read.return_value=json.dumps(row).encode()
        return mock

    def build(self):
        return SandboxBoundClaim(url='https://sandbox.example.invalid',path=self.path,
                                 adapter=self.adapter,inbox=self.f.inbox,invitations=self.f.store,
                                 entitlement_get=self.f.get,validate_bearer=lambda k:self.buyer if k==self.auth else None)

    def send(self, **kw):
        env={'PATH_INFO':'/v1/sandbox/claim','REQUEST_METHOD':'POST','wsgi.url_scheme':'https',
             'HTTP_HOST':'sandbox.example.invalid','CONTENT_LENGTH':'0','wsgi.input':io.BytesIO(),
             'HTTP_AUTHORIZATION':'Bearer '+self.auth}
        env.update(kw); reply=[]
        data=b''.join(self.app(env,lambda code,h:reply.append((int(code.split()[0]),dict(h)))))
        self.assertEqual(reply[0][1]['Cache-Control'],'no-store')
        return reply[0][0],data

    def test_signed_receipt_paid_claim_rebuild_reuses_audited_invite(self):
        self.assertEqual(self.send(),(403,b''))
        self.assertEqual(self.f.rows(),[])
        self.assertEqual(self.f.queue(),'queued')
        self.assertEqual(self.f.queue(),'duplicate')
        code,body=self.send()
        self.assertEqual(code,200)
        token=json.loads(body)['invitation']
        self.assertEqual(self.f.store.auth(token),('cus_Replay','sub_Replay'))
        self.assertEqual(self.f.store.audit_checkpoint()[0],1)
        self.f.reopen(self.f.store.audit_checkpoint())
        self.f.inbox=Inbox(self.f.inbox.path)
        self.app=self.build()
        self.assertEqual(self.send(),(200,body))
        self.assertEqual(self.f.store.audit_checkpoint()[0],1)
        self.assertEqual(len(self.f.rows()),1)
        self.assertEqual(sum(verb=='POST' for verb,_ in self.calls),1)

    def test_requires_auth_exact_route_and_no_redirect_identity(self):
        prev=list(self.calls)
        for kw,expected in ((dict(PATH_INFO='/v1/claim'),404),
                            (dict(HTTP_AUTHORIZATION='Bearer '+'Y'*43),401),
                            (dict(QUERY_STRING='session_id=cs_test_Replay'),400),
                            (dict(HTTP_COOKIE='session=browser'),400),
                            (dict(**{'wsgi.url_scheme':'http','HTTP_X_FORWARDED_PROTO':'https'}),400)):
            self.assertEqual(self.send(**kw),(expected,b''))
        self.assertEqual(self.calls,prev)
        self.assertEqual(self.f.rows(),[])
        self.f.queue()
        self.buyer=AuthenticatedBuyer('b'*64,'cus_Replay')
        self.assertEqual(self.send(),(403,b''))
        self.assertEqual(self.calls,prev)

    def test_paid_mode_and_exact_session_receipt_required(self):
        from test_webhooks import NOW,SECRET,event,signed
        self.f.inbox.receive(*signed(event('evt_other','cs_test_Other')),SECRET,now=NOW)
        self.assertEqual(self.send(),(403,b''))
        self.f.queue()
        self.f.data['session']['livemode']=True
        self.assertEqual(self.send(),(403,b''))
        self.f.data['session']['livemode']=False
        self.f.data['session']['payment_status']='unpaid'
        self.assertEqual(self.send(),(403,b''))
        self.assertEqual(self.f.rows(),[])

    def test_existing_delivery_rechecks_refund_and_revocation(self):
        self.f.queue()
        self.assertEqual(self.send()[0],200)
        self.f.data['charge']['amount_refunded']=1
        self.assertEqual(self.send(),(403,b''))
        self.f.data['charge']['amount_refunded']=0
        self.assertTrue(self.f.store.revoke('sub_Replay'))
        self.assertEqual(self.send(),(403,b''))

    def test_mode_private_state_not_interchangeable(self):
        live=CheckoutBinding.create(self.f.root/'live',**self.kw)
        with self.assertRaises(ValueError):
            SandboxBinding(live.path,**self.kw)
        with self.assertRaises(ValueError):
            CheckoutBinding(self.path,**self.kw)
        with self.assertRaises(Denied):
            self.binding.claim(adapter=object(),inbox=self.f.inbox,invitations=self.f.store,
                               entitlement_get=self.f.get)

    def test_custom_aevrix_product_names_preserve_state_separation(self):
        sandbox='prod_aevrix_professional_sandbox'
        live='prod_aevrix_professional'
        sx=SandboxBinding.create(self.f.root/'sandbox_custom',**dict(self.kw, product=sandbox))
        lx=CheckoutBinding.create(self.f.root/'live_custom',**dict(self.kw, product=live))
        self.assertEqual(sx.policy,('price_Replay',sandbox))
        self.assertEqual(lx.policy,('price_Replay',live))
        with self.assertRaises(ValueError):
            SandboxBinding(sx.path,**dict(self.kw, product=live))
        with self.assertRaises(ValueError):
            CheckoutBinding(sx.path,**dict(self.kw, product=sandbox))
        self.assertFalse(sx._valid_session('cs_test_A_extra'))
        self.assertFalse(lx._valid_session('cs_live_A_extra'))
