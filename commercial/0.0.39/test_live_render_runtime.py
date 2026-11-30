"""Validate exact startup with real SQLite and no Stripe/Google calls."""
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from server.checkout_binding import CheckoutBinding
from server.google_sandbox_login import ISSUER
from server.live_buyer_identity import LiveBuyerDirectory
from server.live_delivery import LiveDelivery
from server.live_license import LiveIssuer, _public_hex
from server.live_render_runtime import CutoverNotReady, OWNED_EDGE, PRICE, PRODUCT, SERVICE, compose
from server.live_webhooks import LiveInbox
from server.stripe_checkout import API_VERSION


class RenderLiveRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.source = Path(__file__).parent
        self.values = dict(ORIGIN='https://commercial.example.invalid',
            GOOGLE_CLIENT='123456789012-abcdefghijklmnop.apps.googleusercontent.com',
            GOOGLE_SECRET='oauth-synthetic-secret-do-not-use',
            SANDBOX_GOOGLE_CLIENT='123456789012-abcdefghijklmnoq.apps.googleusercontent.com',
            STRIPE_READ_KEY='rk_live_synthetic_fixture',
            WEBHOOK_SECRET='whsec_synthetic_live_fixture',
            SANDBOX_WEBHOOK_SHA256=sha256(b'whsec_synthetic_test_fixture').hexdigest(),
            SIGNER_SEED_HEX='21'*32, BUYERS_KEY_HEX='29'*32,
            SANDBOX_SIGNER_PUBLIC_HEX=_public_hex(Ed25519PrivateKey.from_private_bytes(b'B'*32)))
        self.env = {'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':SERVICE,
                    **{'AEVRIX_LIVE_'+k:v for k,v in self.values.items()}}

    def stores(self):
        get=self.values.__getitem__
        LiveInbox.create(self.path/'receipts.sqlite', price=PRICE,secret=get('WEBHOOK_SECRET'),
            sandbox_secret_sha256=get('SANDBOX_WEBHOOK_SHA256'))
        LiveBuyerDirectory.create(self.path/'buyers.sqlite',issuer=ISSUER,
            audience=get('GOOGLE_CLIENT'),key=bytes.fromhex(get('BUYERS_KEY_HEX')))
        CheckoutBinding.create(self.path/'checkout.sqlite',authenticate=lambda:None,
            price=PRICE,product=PRODUCT)
        issuer=LiveIssuer(signing_key=Ed25519PrivateKey.from_private_bytes(bytes.fromhex(get('SIGNER_SEED_HEX'))),
            sandbox_public_key_hex=get('SANDBOX_SIGNER_PUBLIC_HEX'),stripe_key=get('STRIPE_READ_KEY'),
            stripe_version=API_VERSION,price=PRICE,product=PRODUCT)
        LiveDelivery.create(self.path/'delivery.sqlite',issuer=issuer,authorize_buyer=lambda *a:None)

    def request(self, app, path, method='GET'):
        env={'wsgi.url_scheme':'https','HTTP_HOST':'commercial.example.invalid',
            'PATH_INFO':path,'REQUEST_METHOD':method}
        seen=[]
        body=b''.join(app(env,lambda status,headers:seen.append((status,dict(headers)))))
        self.assertEqual(body,b'')
        return int(seen[0][0].split()[0]),seen[0][1]

    def test_existing_stores_compose_and_checkout_stays_off(self):
        self.stores()
        before={p.name:p.read_bytes() for p in self.path.iterdir()}
        app=compose(self.env,source=self.source,state=self.path)
        self.assertEqual(self.request(app,'/healthz')[0],200)
        self.assertEqual(self.request(app,'/v1/live/checkout','POST')[0],503)
        self.assertEqual(self.request(app,'/v1/stripe/live/webhook','POST')[0],415)
        status,h=self.request(app,'/v1/signin')
        self.assertEqual(status,303)
        self.assertIn('response_mode=form_post', h['Location'])
        self.assertEqual({p.name:p.read_bytes() for p in self.path.iterdir()},before)

    def test_empty_or_corrupt_state_never_self_initializes(self):
        with self.assertRaises(CutoverNotReady):
            compose(self.env,source=self.source,state=self.path)
        self.assertEqual(list(self.path.iterdir()),[])
        self.stores()
        target=self.path/'delivery.sqlite'
        target.write_bytes(b'not a database')
        with self.assertRaisesRegex(CutoverNotReady,'configuration or state'):
            compose(self.env,source=self.source,state=self.path)
        self.assertEqual(target.read_bytes(),b'not a database')

    def test_refuses_mixed_credentials_missing_inputs_wrong_target_or_symlinks(self):
        self.stores()
        for k,value in [('RENDER_SERVICE_ID','wrong'),('AEVRIX_SANDBOX_OIDC_CLIENT_SECRET','synthetic'),
                        ('AEVRIX_LIVE_STRIPE_READ_KEY','rk_test_synthetic'),
                        ('AEVRIX_LIVE_SIGNER_SEED_HEX',self.values['BUYERS_KEY_HEX']),
                        ('AEVRIX_LIVE_WEBHOOK_SECRET','whsec_synthetic_test_fixture'),
                        ('AEVRIX_LIVE_GOOGLE_CLIENT',self.values['SANDBOX_GOOGLE_CLIENT']),
                        ('AEVRIX_LIVE_ORIGIN','https://aevrix-webhook-sandbox-preflight.onrender.com'),
                        ('AEVRIX_LIVE_GOOGLE_SECRET','')]:
            with self.subTest(env=k):
                with self.assertRaises(CutoverNotReady):
                    compose(dict(self.env, **{k:value}),source=self.source,state=self.path)
        path=self.path/'delivery.sqlite'
        target=path.with_name('same-disk.sqlite')
        path.rename(target); path.symlink_to(target)
        with self.assertRaises(CutoverNotReady):
            compose(self.env,source=self.source,state=self.path)
        path.unlink(); os.link(self.path/'checkout.sqlite',path)
        with self.assertRaisesRegex(CutoverNotReady,'separate stores'):
            compose(self.env,source=self.source,state=self.path)

    def test_exact_reused_edge_requires_explicit_cutover_and_no_sandbox_configuration(self):
        self.stores()
        env=dict(self.env, AEVRIX_LIVE_ORIGIN=OWNED_EDGE)
        with self.assertRaises(CutoverNotReady):
            compose(env,source=self.source,state=self.path)
        env["AEVRIX_LIVE_REUSE_CLOSED_PAID_EDGE"]="1"
        app=compose(env,source=self.source,state=self.path)
        self.assertEqual(app.host, OWNED_EDGE.split("://",1)[1])
        self.assertEqual(app.browser.signin.flow.redirect_uri, OWNED_EDGE+"/v1/signin/callback")
        for changed in ({"AEVRIX_LIVE_ORIGIN":"https://another-preflight.onrender.com"},
                        {"AEVRIX_SANDBOX_OIDC_CLIENT_SECRET":"synthetic"},
                        {"AEVRIX_LIVE_REUSE_CLOSED_PAID_EDGE":"yes"}):
            with self.assertRaises(CutoverNotReady):
                compose(dict(env,**changed),source=self.source,state=self.path)

    def test_checkout_pilot_is_private_opt_in_and_admits_only_one_verified_principal(self):
        from unittest.mock import patch
        from server.beta import Denied
        from server.live_buyer_identity import VerifiedSubject
        from server.live_customer_enrollment import CustomerEnrollment, StripeLiveCustomerEnrollment

        self.stores()
        directory=LiveBuyerDirectory(self.path/'buyers.sqlite',issuer=ISSUER,
            audience=self.values['GOOGLE_CLIENT'], key=bytes.fromhex(self.values['BUYERS_KEY_HEX']))
        subject=VerifiedSubject(ISSUER,directory.audience,'verified-operator')
        principal=directory.principal(subject)
        env=dict(self.env,AEVRIX_LIVE_ORIGIN='https://aevrix-billing.onrender.com',
                 AEVRIX_LIVE_CHECKOUT_PILOT='1',AEVRIX_LIVE_CHECKOUT_PILOT_PRINCIPAL=principal,
                 AEVRIX_LIVE_STRIPE_CHECKOUT_WRITE_KEY='rk_live_synthetic_pilot')
        with self.assertRaises(CutoverNotReady):
            compose(env,source=self.source,state=self.path)
        CustomerEnrollment(directory,permit=lambda _:False).initialize()
        for field in ('AEVRIX_LIVE_STRIPE_CHECKOUT_WRITE_KEY','AEVRIX_LIVE_CHECKOUT_PILOT_PRINCIPAL'):
            with self.assertRaises(CutoverNotReady):
                compose({k:v for k,v in env.items() if k!=field},source=self.source,state=self.path)
        with self.assertRaises(CutoverNotReady):
            compose(dict(env,AEVRIX_LIVE_STRIPE_CHECKOUT_WRITE_KEY=self.values['STRIPE_READ_KEY']),
                    source=self.source,state=self.path)

        proof=dict(id='cus_Operator',object='customer',livemode=True,
                   metadata={'aevrix_principal':principal,'project':'aevrix'})
        with patch.object(StripeLiveCustomerEnrollment,'create',return_value=proof) as create, \
                patch.object(StripeLiveCustomerEnrollment,'retrieve',return_value=proof):
            app=compose(env,source=self.source,state=self.path)
            self.assertIs(app.checkout.sessions,app.browser.signin.sessions)
            resolve=app.browser.signin.flow.directory.resolve
            with self.assertRaises(Denied):
                resolve(VerifiedSubject(ISSUER,directory.audience,'other-account'))
            create.assert_not_called()
            buyer=resolve(subject)
            self.assertEqual(buyer.customer,'cus_Operator')
            self.assertEqual(resolve(subject),buyer)
            self.assertEqual(create.call_count,1)
            token=app.checkout.sessions.issue(buyer)
            self.assertEqual(app.checkout.sessions.resolve(token),buyer)
            directory.disable(subject)
            with self.assertRaises(Denied):
                app.checkout.sessions.resolve(token)
