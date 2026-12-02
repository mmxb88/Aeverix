from email.message import Message
import hashlib
import json
import io
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from server import live_google_identity as identity
from server import live_delivery_response as wire
from server import live_render_runtime as runtime
from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject, MARKER
from server.live_managed_state import initialize as initialize_managed
from server.live_state_bootstrap import initialize
from server.live_webhook_relay import PRIVATE_PORT as WEBHOOK_PORT


class ManagedStartupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = Path(__file__).resolve().parents[1]
        self.env = {'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':runtime.SERVICE,
                    'AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT':'g'*43}
        self.env.update({runtime.PREFIX+k:v for k,v in {
          'ORIGIN':identity.EDGE,
          'GOOGLE_CLIENT':'123456789012-'+'a'*26+'.apps.googleusercontent.com',
          'SANDBOX_GOOGLE_CLIENT':'123456789013-'+'b'*26+'.apps.googleusercontent.com',
          'GOOGLE_SECRET':'GOCSPX-'+'c'*24,
          'STRIPE_READ_KEY':'rk_'+'live_'+'read_fixture',
          'WEBHOOK_SECRET':'wh'+'sec_'+'synthetic'*2,
          'SANDBOX_WEBHOOK_SHA256':'c'*64,
          'SIGNER_SEED_HEX':'a1'*32,'SANDBOX_SIGNER_PUBLIC_HEX':'b2'*32,'BUYERS_KEY_HEX':'c3'*32,
        }.items()})
        no_net = patch('socket.create_connection',side_effect=AssertionError('unexpected network'))
        no_net.start()
        self.addCleanup(no_net.stop)
        initialize(self.env,source=self.source,state=self.root)
        directory=LiveBuyerDirectory(self.root/'buyers.sqlite',issuer=identity.ISSUER,
            audience=self.env[runtime.PREFIX+'GOOGLE_CLIENT'],key=bytes.fromhex('c3'*32))
        sub=VerifiedSubject(directory.issuer,directory.audience,'fixture-subject')
        self.principal=directory.principal(sub)
        directory.enrol(sub,'cus_Fixture',read_customer=lambda customer: dict(
            object='customer',id=customer,livemode=True,metadata={MARKER:self.principal}))
        self.config={**self.env,runtime.PREFIX+'MANAGED':'1',runtime.PREFIX+'MANAGED_HOLD':'0',
            runtime.PREFIX+'MANAGED_COHORT_JSON':json.dumps({'markets':['CA'],'entries':[
                {'market':'CA','principal':self.principal,'customer':'cus_Fixture'}]}),
            runtime.PREFIX+'MANAGED_WRITE_KEY':'rk_'+'live_'+'write_fixture'}

    def private_stores(self):
        initialize_managed({**self.env,runtime.PREFIX+'MANAGED_INIT':'1'},state=self.root)

    def test_layout_and_backward_compatibility(self):
        old = runtime.compose(self.env,source=self.source,state=self.root)
        self.assertIsNone(old.checkout)
        self.assertFalse(hasattr(old,'managed_identity'))
        with self.assertRaises(ValueError):
            runtime.compose(self.config,source=self.source,state=self.root)
        self.private_stores()
        app=runtime.compose(self.config,source=self.source,state=self.root)
        self.assertTrue(callable(app.managed_identity))
        self.assertIsNone(app.checkout)
        self.assertEqual((WEBHOOK_PORT,identity.PRIVATE_PORT),(10044,10045))
        with patch.object(identity,'PrivateTLS',side_effect=lambda address, handler, tls:address):
            self.assertEqual(identity.private_identity_listener(self.config,'127.0.0.1',None,pilot_app=app),
                             ('127.0.0.1',10045))
        with self.assertRaises(ValueError):
            runtime.compose({**self.config,runtime.PREFIX+'CHECKOUT_PILOT':'1'},source=self.source,state=self.root)
        self.assertFalse(hasattr(runtime.compose(self.env,source=self.source,state=self.root),'managed_identity'))

    def test_public_configuration_excludes_cohort_and_pilot(self):
        from server.live_managed_public import initialize_public_enrollment
        self.private_stores()
        public = dict(self.config)
        del public[runtime.PREFIX+'MANAGED_COHORT_JSON']
        public.update({runtime.PREFIX+'MANAGED_PUBLIC':'1',
                       runtime.PREFIX+'MANAGED_CUSTOMER_WRITE_KEY':'rk_live_customer_fixture',
                       runtime.PREFIX+'MANAGED_HOLD':'1'})
        initialize_public_enrollment({**self.env,runtime.PREFIX+'MANAGED_PUBLIC_INIT':'1'},
                                     state=self.root)
        self.assertTrue(callable(runtime.compose(public,source=self.source,state=self.root).managed_identity))
        with self.assertRaises(ValueError):
            runtime.compose({**public,runtime.PREFIX+'MANAGED_COHORT_JSON':'{}'},source=self.source,state=self.root)
        with self.assertRaises(ValueError):
            runtime.compose({**public,runtime.PREFIX+'MANAGED_PUBLIC':'0'},source=self.source,state=self.root)

    def test_no_reinitialization_and_no_acl_relaxation(self):
        self.private_stores()
        with self.assertRaises(ValueError):
            self.private_stores()
        # The ports and legacy readers do not grant authorization to a Managed request.
        app=runtime.compose(self.config,source=self.source,state=self.root)
        handler=identity.protect_private(app.managed_identity,
                    identity.identity_grant(self.env['AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT']),
                    form_post=True,managed=True)
        env={'PATH_INFO':identity.MANAGED_CHECKOUT,'REQUEST_METHOD':'POST',
             'HTTP_HOST':identity.PUBLIC_HOST,'wsgi.url_scheme':'https','HTTP_ORIGIN':identity.EDGE}
        replies=[]
        handler(env,lambda status,headers:replies.append(status))
        self.assertEqual(replies,['403 Forbidden'])
        with sqlite3.connect(self.root/'managed-checkout.sqlite') as db:
            self.assertEqual(db.execute('select count(*) from bindings').fetchone()[0],0)

    def test_private_hold_blocks_purchase_independent_of_edge(self):
        self.private_stores()
        app=runtime.compose({**self.config,runtime.PREFIX+'MANAGED_HOLD':'1'},source=self.source,state=self.root)
        env={'PATH_INFO':identity.MANAGED_CHECKOUT,'REQUEST_METHOD':'POST',
             'HTTP_HOST':identity.PUBLIC_HOST,'wsgi.url_scheme':'https','HTTP_ORIGIN':identity.EDGE}
        replies=[]
        app.managed_identity(env,lambda status,headers:replies.append(status))
        self.assertEqual(replies,['503 Service Unavailable'])
        with sqlite3.connect(self.root/'managed-checkout.sqlite') as db:
            self.assertEqual(db.execute('select count(*) from bindings').fetchone()[0],0)

    def test_post_origin_and_return_status_gate(self):
        env={'PATH_INFO':identity.MANAGED_LICENSE,'REQUEST_METHOD':'POST','HTTP_HOST':identity.PUBLIC_HOST,
             'wsgi.url_scheme':'https','HTTP_ORIGIN':identity.EDGE}
        self.assertIsNotNone(identity._request(env,managed=True))
        self.assertIsNone(identity._request(env,delivery=True))
        self.assertIsNone(identity._request(dict(env,HTTP_SEC_FETCH_SITE='cross-site'),managed=True))
        with self.assertRaises(ValueError):
            identity._methods(True,False,True)
        class Response:
            status=200
            headers=Message()
            headers['Cache-Control']='no-store'
            headers['Content-Length']='0'
            def read(self,n): return b''
        response=Response()
        with self.assertRaises(ValueError):
            identity._filtered(identity.STATUS,response,managed=True)
        response.headers[identity.MANAGED_READY]='1'
        self.assertEqual(identity._filtered(identity.STATUS,response,managed=True),())

    def test_managed_trust_metadata_is_only_returned_by_the_new_protocol(self):
        trust=dict(public_key_hex='f'*64,customer_id='cus_Fixture',subscription_id='sub_Fixture',
                   price_id=runtime.PRICE,live_mode=True)
        body=json.dumps({'license':'synthetic.signature','trust':trust}).encode('ascii')
        headers=wire._headers(wire.LICENSE,200,len(body))
        self.assertEqual(wire.validate(wire.LICENSE,200,headers,io.BytesIO(body).read,managed=True)[1],body)
        with self.assertRaises(ValueError):
            wire.validate(wire.LICENSE,200,headers,io.BytesIO(body).read)
        self.assertIn(b'aevrix-professional-trust.json',identity.MANAGED_DELIVERY_HTML)
        self.assertNotIn(b'aevrix-professional-trust.json',identity.delivery_ui.HTML)

    def test_official_redirect_mode_disallows_other_hosts(self):
        class Response:
            status=303
            def read(self,n): return b''
        response=Response()
        response.headers=Message()
        response.headers['Cache-Control']='no-store'
        response.headers['Content-Length']='0'
        response.headers['Location']='https://example.invalid/c/pay/cs_live_x#fixture'
        with self.assertRaises(ValueError):
            identity._filtered(identity.MANAGED_CHECKOUT,response,managed=True)

if __name__=='__main__':
    unittest.main()
