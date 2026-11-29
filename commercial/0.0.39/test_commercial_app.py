import hashlib
import io
import json
import os
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import verify
from server.beta import Beta
from server.commercial_app import assemble, build
from server.gateway import Gateway
from server.stripe_lookup import StripeLookup
from test_webhooks import NOW, SECRET
import test_delivery


class CommercialAppTests(unittest.TestCase):
    def setUp(self):
        self.d = test_delivery.DeliveryTests()
        self.d.setUp()
        self.addCleanup(self.d.doCleanups)
        self.f = self.d.f
        self.archive = b'synthetic commercial archive test bytes'
        self.pin = hashlib.sha256(self.archive).hexdigest()
        lookup = StripeLookup(self.f.get, 'price_Replay', 'prod_Replay', clock=lambda: self.f.now)
        self.beta = Beta(Ed25519PrivateKey.generate(), lookup.price, [], lookup, self.archive,
                         self.pin, clock=lambda: self.f.now, registry=self.f.store)
        self.gateway = Gateway(self.beta, 'https://example.test', workers=1)
        self.app = assemble(self.gateway, self.f.inbox, self.d.claims, SECRET)

    def send(self, path, method='POST', body=b'', **headers):
        env = {'wsgi.url_scheme':'https', 'HTTP_HOST':'example.test', 'PATH_INFO':path,
               'REQUEST_METHOD':method, 'CONTENT_LENGTH':str(len(body)), 'wsgi.input':io.BytesIO(body)}
        env.update(headers)
        seen = []
        with patch('server.webhooks.time.time', return_value=NOW):
            out = b''.join(self.app(env, lambda status, fields: seen.append((status,dict(fields)))))
        self.assertEqual(len(seen),1)
        self.assertEqual(seen[0][1]['Cache-Control'],'no-store')
        return int(seen[0][0].split()[0]), out, seen[0][1]

    def webhook(self):
        raw, signature = self.f.receipt
        return self.send('/v1/stripe/webhook', body=raw, CONTENT_TYPE='application/json',
                         HTTP_STRIPE_SIGNATURE=signature)[0]

    def claim(self):
        return self.send('/v1/claim', HTTP_AUTHORIZATION='Bearer '+self.d.cap)

    def license(self, token):
        return self.send('/v1/license', HTTP_AUTHORIZATION='Bearer '+token)

    def download(self, token, license):
        return self.send('/v1/download','GET',HTTP_AUTHORIZATION='Bearer '+token,HTTP_X_AEVRIX_LICENSE=license)

    def test_complete_checkout_claim_activation_download(self):
        self.assertEqual(self.claim()[0],403)
        self.assertEqual(self.webhook(),204)
        self.assertEqual(self.webhook(),204)
        status, body, _ = self.claim()
        self.assertEqual(status,200)
        token = json.loads(body)['invitation']
        self.assertEqual(token,self.f.token)
        self.assertEqual(self.claim()[1],body)
        status, body, _ = self.license(token)
        self.assertEqual(status,200)
        license = json.loads(body)['license']
        verify(license,self.beta.trust('cus_Replay','sub_Replay'),self.f.now)
        status, body, headers = self.download(token,license)
        self.assertEqual((status,body),(200,self.archive))
        self.assertEqual(headers['X-Archive-SHA256'],self.pin)
        self.assertEqual(self.f.store.audit_checkpoint()[0],3)
        self.assertEqual(len(self.f.calls),24)
        self.f.data['charge']['amount_refunded']=100
        self.assertEqual(self.download(token,license)[0],403)
        self.f.store.revoke('sub_Replay')
        self.assertEqual(self.license(token)[0],401)
        self.assertEqual(self.claim()[0],403)

    def test_route_separation_and_authentication(self):
        self.assertEqual(self.send('/healthz','GET')[0],200)
        self.assertEqual(self.send('/unknown','GET')[0],404)
        self.assertEqual(self.send('/v1/claim','GET')[0],405)
        self.assertEqual(self.send('/v1/license',HTTP_AUTHORIZATION='Bearer '+self.d.cap)[0],401)
        self.assertEqual(self.send('/v1/claim',HTTP_AUTHORIZATION='Bearer '+self.f.token)[0],403)
        self.assertEqual(self.send('/v1/stripe/webhook',HTTP_AUTHORIZATION='Bearer '+self.d.cap)[0],415)
        self.assertEqual(self.f.calls,[])

    def test_shared_slots_leave_receipt_path_independent(self):
        self.gateway.slots.acquire()
        try:
            self.assertEqual(self.claim()[0],503)
            self.assertEqual(self.license(self.f.token)[0],503)
            self.assertEqual(self.webhook(),204)
        finally:
            self.gateway.slots.release()
        self.assertEqual(self.claim()[0],200)

    def test_failed_receipt_cannot_enable_claim(self):
        with patch.object(self.f.inbox,'receive',side_effect=OSError('fixture')):
            self.assertEqual(self.webhook(),503)
        self.assertEqual(self.claim()[0],403)
        self.assertEqual(self.f.calls,[])
        self.assertEqual(self.webhook(),204)
        self.assertEqual(self.claim()[0],200)

    def test_policy_mismatch_denied(self):
        self.beta.lookup.amount=2000
        with self.assertRaises(ValueError): assemble(self.gateway,self.f.inbox,self.d.claims,SECRET)
        self.beta.lookup.amount=1900
        with self.assertRaises(ValueError): assemble(self.gateway,self.f.inbox,self.d.claims,'bad')

    def test_real_startup_with_synthetic_pin_and_no_network(self):
        root = self.f.root
        separate = root/'external'; separate.mkdir(mode=0o700)
        cp = separate/'checkpoint'; seq, mac = self.f.store.audit_checkpoint()
        cp.write_text(f'aevrix.audit.checkpoint.v1 {seq} {mac}\n'); cp.chmod(0o600)
        audit, signing, archive, config = [root/name for name in ('audit.key','signing.key','test.zip','config.json')]
        audit.write_bytes(self.f.audit.key); signing.write_bytes(os.urandom(32)); archive.write_bytes(self.archive)
        config.write_text(json.dumps(dict(db=str(self.f.store.path),signing_key=str(signing),audit_key=str(audit),
            checkpoint=str(cp),archive=str(archive),price='price_Replay',product='prod_Replay',
            stripe_version='2026-09-30.preview',origin='https://example.test')))
        for path in (audit,signing,archive,config): path.chmod(0o600)
        env={'AEVRIX_STRIPE_TEST_KEY':'rk_test_fixture','AEVRIX_WEBHOOK_INBOX':str(self.f.inbox.path),
             'AEVRIX_CLAIM_DIR':str(self.d.directory),'AEVRIX_STRIPE_WEBHOOK_SECRET':SECRET}
        factories=[]
        def factory(key,version):
            factories.append((key,version)); return self.f.get
        # The unmodified production pin must refuse this synthetic archive.
        with self.assertRaises(ValueError): build(config,env,factory)
        self.assertEqual(factories,[])
        with patch('server.hosted.ARCHIVE_SHA256',self.pin):
            self.app=build(config,env,factory)
            self.assertEqual(self.send('/healthz','GET')[0],200)
            self.assertEqual(self.f.calls,[])
            self.assertEqual(len(factories),1)
            with self.assertRaises(ValueError): build(config,dict(env,AEVRIX_STRIPE_TEST_KEY='rk_live_fixture'),factory)
            with self.assertRaises(ValueError): build(config,dict(env,AEVRIX_CLAIM_DIR='relative'),factory)
        self.assertEqual(len(factories),1)
