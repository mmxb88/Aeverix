"""Actual TLS on loopback, fake upstream exchange; no Stripe or external IdP."""
from http.client import HTTPSConnection
from http.cookies import SimpleCookie
from pathlib import Path
import ssl
import tempfile
import threading
import unittest
from urllib.parse import urlencode
from wsgiref.simple_server import make_server

from cryptography.hazmat.primitives import serialization

from server.live_buyer_identity import VerifiedSubject
from server.live_oidc_flow import COOKIE
from server.live_oidc_http import (
    BuyerSessions, SignInHttp, SESSION, SESSION_TTL, START, RETURN, STATUS, LOGOUT,
)
import test_audit_tls
import test_live_oidc as fixture
import test_live_oidc_flow as flow_fixture
import test_remote_client


class SignInHttpsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_remote_client.RemoteTests.setUpClass()
        flow_fixture.LiveOidcFlowTests.setUpClass()

    def setUp(self):
        self.fx = flow_fixture.LiveOidcFlowTests()
        self.addCleanup(self.fx.doCleanups)
        self.fx.setUp()
        self.http = make_server('127.0.0.1', 0, lambda e,s:[],
                                 handler_class=test_audit_tls.QuietTLSHandler)
        self.addCleanup(self.http.server_close)
        self.origin = f'https://127.0.0.1:{self.http.server_port}'
        self.fx.flow.redirect_uri = self.origin+RETURN
        self.sessions = BuyerSessions(recheck=self.fx.directory.recheck_buyer,
                                      clock=lambda: self.fx.tick)
        app = SignInHttp(external_origin=self.origin, flow=self.fx.flow,
                         sessions=self.sessions)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        cert, key = root/'cert.pem', root/'key.pem'
        owner = test_remote_client.RemoteTests
        cert.write_bytes(owner.cert.public_bytes(serialization.Encoding.PEM))
        key.write_bytes(owner.key.private_bytes(serialization.Encoding.PEM,
                               serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        key.chmod(0o600)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(cert,key)
        self.http.socket = tls.wrap_socket(self.http.socket, server_side=True)
        self.context = ssl.create_default_context(cafile=cert)
        self.http.set_app(app)
        thread = threading.Thread(target=self.http.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(thread.join,3)
        self.addCleanup(self.http.shutdown)

    def request(self, path, *, cookie=None, method='GET', **headers):
        if cookie is not None:
            headers['Cookie'] = cookie
        conn = HTTPSConnection('127.0.0.1', self.http.server_port,
                               context=self.context,timeout=3)
        try:
            conn.request(method,path,headers=headers)
            resp=conn.getresponse()
            return resp.status,resp.headers,resp.read()
        finally:
            conn.close()

    @staticmethod
    def cookies(headers):
        jar=SimpleCookie()
        for value in headers.get_all('Set-Cookie',[]):
            jar.load(value)
        return jar

    def start(self, previous=None):
        from urllib.parse import parse_qs, urlsplit
        status,h,body=self.request(START, cookie=previous)
        self.assertEqual((status,body),(303,b''))
        self.assertEqual(h['Cache-Control'],'no-store')
        q=parse_qs(urlsplit(h['Location']).query)
        browser=self.cookies(h)[COOKIE]
        self.assertEqual(q['redirect_uri'],[self.origin+RETURN])
        self.fx.signer.claims['nonce']=q['nonce'][0]
        callback=RETURN+'?'+urlencode(dict(state=q['state'][0],code='upstream-code',iss=fixture.ISS))
        return callback,f'{COOKIE}={browser.value}'

    def finish(self, callback, browser):
        status,h,body=self.request(callback,cookie=browser)
        self.assertEqual((status,body),(303,b''))
        self.assertEqual(h['Location'], STATUS)
        self.assertEqual(h['Referrer-Policy'],'no-referrer')
        self.assertEqual(h['Cache-Control'],'no-store')
        cookies=self.cookies(h)
        self.assertEqual(cookies[COOKIE]['max-age'],'0')
        s=cookies[SESSION]
        self.assertTrue(s['secure'] and s['httponly'])
        self.assertEqual((s['samesite'],s['max-age']),('Lax',str(SESSION_TTL)))
        return f'{SESSION}={s.value}'

    def test_signed_login_tls_logout_and_replay(self):
        callback, browser=self.start()
        session=self.finish(callback,browser)
        self.assertEqual(self.request(STATUS,cookie=session)[0],200)
        self.assertEqual(self.request(STATUS)[0],401)
        self.assertEqual(self.request(callback,cookie=browser)[0],401)
        self.assertEqual(self.request(LOGOUT,cookie=session,method='POST',Origin='https://other.test')[0],403)
        self.assertEqual(self.request(STATUS,cookie=session)[0],200)
        self.assertEqual(self.request(LOGOUT,cookie=session,method='POST',Origin=self.origin)[0],200)
        self.assertEqual(self.request(STATUS,cookie=session)[0],401)
        self.assertEqual(len(self.fx.calls),1)

    def test_ambiguous_or_untrusted_requests_never_exchange_code(self):
        callback, browser=self.start()
        for url, cookie, extra in (
            (callback+'&code=second',browser,{}),
            (callback+'&%73tate=second',browser,{}),
            (callback.replace('upstream-code','%9Z'),browser,{}),
            (callback,browser+'; '+browser,{}),
            (callback,browser,{'Host':'other.example.test'}),
        ):
            self.assertIn(self.request(url,cookie=cookie,**extra)[0],(400,401))
        self.assertEqual(self.fx.calls,[])
        self.finish(callback,browser)

    def test_relogin_rotation_expiration_and_directory_revocation(self):
        c,b=self.start(); old=self.finish(c,b)
        c,b=self.start(old); fresh=self.finish(c,b+'; '+old)
        self.assertNotEqual(old,fresh)
        self.assertEqual(self.request(STATUS,cookie=old)[0],401)
        self.fx.tick=SESSION_TTL
        self.assertEqual(self.request(STATUS,cookie=fresh)[0],401)
        c,b=self.start(); active=self.finish(c,b)
        self.assertEqual(self.request(STATUS,cookie=active)[0],200)
        self.fx.directory.disable(VerifiedSubject(fixture.ISS,fixture.AUD,'buyer-A'))
        self.assertEqual(self.request(STATUS,cookie=active)[0],401)
