"""Exercise the code exchange over loopback TLS with no real provider."""
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import ssl
import tempfile
import threading
import unittest
from urllib.parse import parse_qs

from cryptography.hazmat.primitives import serialization

from server.beta import Denied
from server.live_oidc_exchange import MAX_RESPONSE, OidcCodeExchange
import test_live_oidc as fixture
import test_live_oidc_flow as flow_fixture
import test_remote_client

CLIENT, SECRET = fixture.AUD, 'fixture-secret+colon:only'
CALLBACK = 'https://shop.example.test/oidc/callback'
CODE, VERIFIER = 'dummy+code', 'K'*43
PAYLOAD = dict(id_token='signed.id.token.example',access_token='discard-this',token_type='Bearer')


class OidcExchangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_remote_client.RemoteTests.setUpClass()
        flow_fixture.LiveOidcFlowTests.setUpClass()

    def setUp(self):
        fixture_server = self
        self.requests = []
        self.response = (200, [('Content-Type','application/json')], json.dumps(PAYLOAD).encode())
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                data=self.rfile.read(int(self.headers['Content-Length']))
                fixture_server.requests.append((self.path,self.headers['Authorization'],parse_qs(data.decode())))
                status, headers, payload=fixture_server.response
                self.send_response(status)
                for key,value in headers:
                    self.send_header(key,value)
                if not any(k.lower()=='content-length' for k,_ in headers):
                    self.send_header('Content-Length',str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            def log_message(self,*_):
                pass
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        cert,key=root/'cert.pem',root/'key.pem'
        owner=test_remote_client.RemoteTests
        cert.write_bytes(owner.cert.public_bytes(serialization.Encoding.PEM))
        key.write_bytes(owner.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()))
        key.chmod(0o600)
        self.server=HTTPServer(('127.0.0.1',0),Handler)
        self.addCleanup(self.server.server_close)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version=ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(cert,key)
        self.server.socket=tls.wrap_socket(self.server.socket,server_side=True)
        self.origin=f'https://127.0.0.1:{self.server.server_port}'
        self.ca=cert
        self.exchange=self.make_exchange(cert)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(thread.join,3)
        self.addCleanup(self.server.shutdown)

    def make_exchange(self,ca,endpoint=None):
        return OidcCodeExchange(token_endpoint=endpoint or self.origin+'/token',client_id=CLIENT,
                                client_secret=SECRET,redirect_uri=CALLBACK,ca_file=ca)

    def send(self, exchange=None, **overrides):
        args=dict(code=CODE, code_verifier=VERIFIER, client_id=CLIENT, redirect_uri=CALLBACK)
        return (exchange or self.exchange)(**(args|overrides))

    def test_fixed_endpoint_posts_pkce_and_does_not_return_access_token(self):
        self.assertEqual(self.send(),PAYLOAD['id_token'])
        path,auth,form=self.requests[0]
        self.assertEqual(path,'/token')
        self.assertEqual(base64.b64decode(auth.removeprefix('Basic ')).decode(),
                         CLIENT+':fixture-secret%2Bcolon%3Aonly')
        self.assertEqual(form,dict(grant_type=['authorization_code'],code=[CODE],
                                   code_verifier=[VERIFIER],redirect_uri=[CALLBACK]))

    def test_untrusted_certificate_or_hostname_and_wrong_callback_denied(self):
        for exchange in (self.make_exchange(None),
                         self.make_exchange(self.ca,self.origin.replace('127.0.0.1','localhost')+'/token')):
            with self.assertRaises(Denied): self.send(exchange)
        with self.assertRaises(Denied): self.send(redirect_uri='https://foreign.test/callback')
        self.assertEqual(self.requests,[])

    def test_redirects_and_invalid_provider_responses_fail_closed(self):
        for response in (
            (302,[('Location',self.origin+'/second'),('Content-Type','application/json')],b'{}'),
            (200,[('Content-Type','text/plain')],b'{}'),
            (200,[('Content-Type','application/json; charset="utf-8')],b'{}'),
            (200,[('Content-Type','application/json'),('Content-Type','application/json')],b'{}'),
            (200,[('Content-Type','application/json'),('Content-Encoding','gzip')],b'{}'),
            (200,[('Content-Type','application/json')],b'x'*(MAX_RESPONSE+1)),
            (200,[('Content-Type','application/json')],b'{"id_token":"a","id_token":"b"}'),
            (200,[('Content-Type','application/json')],b'{"error":"invalid_grant"}'),
        ):
            self.response=response
            with self.subTest(status=response[0]),self.assertRaises(Denied):
                self.send()
        self.assertEqual([r[0] for r in self.requests],['/token']*8)

    def test_verified_login_reaches_exact_customer_through_real_tls_exchange(self):
        flow=flow_fixture.LiveOidcFlowTests()
        self.addCleanup(flow.doCleanups)
        flow.setUp()
        flow.flow._exchange=self.exchange
        _,query,cookie=flow.begin()
        body=json.dumps(PAYLOAD | {'id_token':flow.signer.token()}).encode()
        self.response=(200,[('Content-Type','application/json; charset=utf-8')],body)
        self.assertEqual(flow.finish(query,cookie).customer,'cus_test')
        self.assertEqual(len(self.requests),1)

    def test_complete_browser_login_uses_two_independent_tls_connections(self):
        import test_live_oidc_http as browser_fixture
        browser_fixture.SignInHttpsTests.setUpClass()
        shop=browser_fixture.SignInHttpsTests()
        self.addCleanup(shop.doCleanups)
        shop.setUp()
        shop.fx.flow._exchange=OidcCodeExchange(
            token_endpoint=self.origin+'/token',client_id=CLIENT,client_secret=SECRET,
            redirect_uri=shop.origin+browser_fixture.RETURN,ca_file=self.ca)
        callback,browser_cookie=shop.start()
        self.response=(200,[('Content-Type','application/json')],
                       json.dumps(PAYLOAD | {'id_token':shop.fx.signer.token()}).encode())
        session=shop.finish(callback,browser_cookie)
        self.assertEqual(shop.request(browser_fixture.STATUS,cookie=session)[0],200)
        self.assertEqual(shop.request(callback,cookie=browser_cookie)[0],401)
        self.assertEqual(len(self.requests),1)
