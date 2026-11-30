import io
import json
import unittest

from server.beta import Denied
from server.google_sandbox_login import (
    AUDIENCE, EDGE, ENABLE, GoogleKeyVerifier, ISSUER, PRIVATE_ID, SECRET, from_sandbox_environment,
)
import test_live_oidc as fixture

CLIENT='714998809521-exampleonlyabcdefghijkl.apps.googleusercontent.com'


class SandboxGoogleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.LiveOidcTests.setUpClass()

    def setUp(self):
        self.fixture=fixture.LiveOidcTests()
        self.fixture.setUp()
        self.fixture.claims.update(iss=ISSUER,aud=CLIENT)
        self.now,self.calls,self.fail=100,0,False
        self.payload=self.keys('k1')
        self.verify=GoogleKeyVerifier(CLIENT,fetch=self.fetch,clock=lambda:self.now)

    def keys(self,kid):
        n=self.fixture.key.public_key().public_numbers().n
        return json.dumps(dict(keys=[dict(kty='RSA',use='sig',alg='RS256',kid=kid,
                            n=fixture.enc(n.to_bytes(256,'big')),e='AQAB')])).encode()

    def fetch(self):
        self.calls+=1
        if self.fail: raise OSError()
        return self.payload

    def checked(self,kid='k1'):
        token=self.fixture.token(header=dict(alg='RS256',kid=kid))
        return self.verify.verify(token,nonce=fixture.NONCE,now=fixture.NOW)

    def test_cache_rotation_throttle_and_fail_closed_at_expiry(self):
        self.assertEqual(self.checked().subject,'buyer-A')
        self.checked()
        with self.assertRaises(Denied): self.checked('k2')
        self.assertEqual(self.calls,1)
        self.now=121
        self.payload=self.keys('k2')
        self.assertEqual(self.checked('k2').subject,'buyer-A')
        with self.assertRaises(Denied): self.checked()
        self.assertEqual(self.calls,2)
        self.now=242;self.fail=True
        with self.assertRaises(Denied): self.checked('k2')
        with self.assertRaises(Denied): self.checked('k2')
        self.assertEqual(self.calls,3)

    def test_configuration_fails_closed_and_mount_has_no_payment_paths(self):
        env={'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':PRIVATE_ID,
             ENABLE:'1',AUDIENCE:CLIENT,SECRET:'mock-secret-1234567890'}
        for override in ({ENABLE:'0'},{'RENDER_SERVICE_TYPE':'web'},{'RENDER_SERVICE_ID':'wrong'},
                         {AUDIENCE:'wrong'},{SECRET:''},{'ANY_STRIPE_KEY':'fixture-value'}):
            with self.subTest(),self.assertRaises(ValueError):
                from_sandbox_environment(env|override)
        app=from_sandbox_environment(env)
        for path, expected in (('/v1/signin','303'),('/v1/live/license','404'),
                                ('/v1/stripe/sandbox/checkout-handoff','404'),
                                ('/v1/checkout','404')):
            statuses=[]
            wsgi={'wsgi.url_scheme':'https','HTTP_HOST':EDGE[8:],'REQUEST_METHOD':'GET',
                  'PATH_INFO':path,'wsgi.input':io.BytesIO()}
            app(wsgi,lambda status,headers:statuses.append((status,dict(headers))))
            self.assertTrue(statuses[0][0].startswith(expected))
            if expected=='303':
                self.assertTrue(statuses[0][1]['Location'].startswith(ISSUER+'/'))
                self.assertIn('scope=openid',statuses[0][1]['Location'])

    def test_synthetic_google_callback_opens_status_only_and_replay_denied(self):
        from urllib.parse import parse_qs, urlencode, urlsplit
        from unittest.mock import patch
        from server.live_oidc_flow import COOKIE
        from server.live_oidc_http import RETURN, SESSION, STATUS
        env={'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':PRIVATE_ID,
             ENABLE:'1',AUDIENCE:CLIENT,SECRET:'mock-secret-1234567890'}
        app=from_sandbox_environment(env)
        app.flow.verifier=self.verify
        app.flow._utc=lambda:fixture.NOW

        def get(path,query='',cookie=''):
            out=[]
            body=app({'wsgi.url_scheme':'https','HTTP_HOST':EDGE[8:],'REQUEST_METHOD':'GET',
                      'PATH_INFO':path,'QUERY_STRING':query,'HTTP_COOKIE':cookie},
                     lambda status,headers:out.append((int(status[:3]), headers)))
            return *out[0],b''.join(body)

        status,header,_=get('/v1/signin')
        self.assertEqual(status,303)
        start=dict(header)
        pre=start['Set-Cookie'].split(';')[0]
        self.assertTrue(pre.startswith(COOKIE+'='))
        q=parse_qs(urlsplit(start['Location']).query)
        self.fixture.claims['nonce']=q['nonce'][0]
        query=urlencode(dict(code='abc',state=q['state'][0],iss=ISSUER))
        with patch.object(app.flow,'_exchange',return_value=self.fixture.token()) as exchanger:
            status,header,_=get(RETURN,query,pre)
            self.assertEqual(status,303)
            session=next(v.split(';')[0] for k,v in header if k=='Set-Cookie' and v.startswith(SESSION+'='))
            self.assertEqual(get(STATUS,cookie=session)[0],200)
            self.assertEqual(get('/v1/checkout',cookie=session)[0],404)
            self.assertEqual(get(RETURN,query,pre)[0],401)
            exchanger.assert_called_once()
