from hashlib import sha256
import io
import sqlite3
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization

from server import live_webhook_relay as relay
from server.live_webhook_http import LiveWebhookEndpoint, PATH
import test_live_webhook_http
from wsgiref.handlers import BaseHandler
from test_live_webhooks import NOW, SANDBOX, event, signed
import test_live_oidc_http
import test_remote_client

HOST='commercial.example.invalid'
GRANT='B'*43


class RelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_oidc_http.SignInHttpsTests.setUpClass()

    def setUp(self):
        h=self.https=test_live_oidc_http.SignInHttpsTests()
        h.setUp(); self.addCleanup(h.doCleanups)
        self.f=test_live_webhook_http.LiveWebhookHTTPTests()
        self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.receiver = LiveWebhookEndpoint(self.f.inbox,HOST,clock=lambda:NOW)
        h.http.set_app(relay.wrap_private(self.receiver,GRANT))
        self.pem=test_remote_client.RemoteTests.cert.public_bytes(serialization.Encoding.PEM)
        self.edge=self.build(GRANT)
        p=patch.multiple(relay,PRIVATE_HOST='127.0.0.1',PRIVATE_PORT=h.http.server_port)
        p.start(); self.addCleanup(p.stop)
        # wsgiref's test server normally emits Content-Length: 0 on 204.
        # The real edge contract requires RFC 9110 framing: no such header.
        previous=BaseHandler.set_content_length
        def length(server):
            if not server.status.startswith('204 '):
                previous(server)
        p=patch.object(BaseHandler,'set_content_length',length)
        p.start(); self.addCleanup(p.stop)
        self.raw,self.sig=signed(event())

    def build(self, grant):
        return relay.LiveWebhookRelay(public_host=HOST,grant=grant,certificate=self.pem,
                                     certificate_sha256=sha256(self.pem).hexdigest())

    def req(self, *, app=None, raw=None, sig=None, **fields):
        raw=self.raw if raw is None else raw
        env={'wsgi.url_scheme':'https','HTTP_HOST':HOST,'PATH_INFO':PATH,
             'REQUEST_METHOD':'POST','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(raw)),
             'HTTP_STRIPE_SIGNATURE': self.sig if sig is None else sig,
             'wsgi.input':io.BytesIO(raw), **fields}
        seen=[]
        body=b''.join((app or self.edge)(env,lambda status,h:seen.append((status,dict(h)))))
        self.assertEqual(body,b'')
        self.assertEqual(seen[0][1]['Cache-Control'],'no-store')
        return int(seen[0][0].split()[0]),seen[0][1]

    def test_real_private_tls_acknowledges_once_and_denies_bad_storage(self):
        with patch.object(self.f.inbox,'receive',side_effect=sqlite3.OperationalError('synthetic')):
            self.assertEqual(self.req()[0],503)
        self.assertEqual(self.f.count(),0)
        self.assertEqual(self.req(raw=self.raw+b' ')[0],400)
        for _ in range(2):
            status,headers=self.req()
            self.assertEqual(status,204)
            self.assertNotIn('Content-Length',headers)
        self.assertEqual(self.f.count(),1)

    def test_wrong_relay_credential_or_sandbox_signature_never_commits(self):
        self.assertEqual(self.req(app=self.build('C'*43))[0],403)
        _,sandbox_sig=signed(event(),key=SANDBOX)
        self.assertEqual(self.req(sig=sandbox_sig)[0],400)
        self.assertEqual(self.f.count(),0)

    def test_refuses_host_path_grant_injection_and_unpinned_certificate(self):
        with patch.object(self.edge,'_connect',side_effect=AssertionError('unexpected egress')):
            for fields,status in [({'PATH_INFO':'/v1/live/checkout'},404),
                         ({'REQUEST_METHOD':'GET'},405),({'HTTP_HOST':'other.invalid'},400),
                         ({'QUERY_STRING':'anything'},400),({relay.AUTH_ENV:GRANT},400),
                         ({'HTTP_TRANSFER_ENCODING':'chunked'},400),
                         ({'CONTENT_LENGTH':'999999'},400)]:
                with self.subTest(fields=list(fields)):
                    self.assertEqual(self.req(**fields)[0],status)
        with self.assertRaises(ValueError):
            relay.LiveWebhookRelay(public_host=HOST,grant=GRANT,certificate=self.pem,
                                   certificate_sha256='0'*64)
