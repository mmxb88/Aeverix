import hashlib
from contextlib import closing
from http.client import HTTPSConnection
from http.server import HTTPServer

import sqlite3
import ssl
from threading import Thread
from unittest import TestCase

from server.live_ingress_rehearsal import PUBLIC, mount

from server.live_webhook_http import PATH, LiveWebhookEndpoint
from server.live_webhook_relay import LiveWebhookRelay, AUTH
import test_live_private_start as private_fixture
GRANT = private_fixture.GRANT
from test_live_webhooks import NOW, SANDBOX, event, signed

class IngressRehearsalTests(TestCase):
    def setUp(self):
        f = self.f = private_fixture.LivePrivateStartTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.receiver = LiveWebhookEndpoint(f.f.inbox, PUBLIC, clock=lambda: NOW)
        self.listener = f.server()
        self.body, self.sig = signed(event('invoice.paid','evt_A','in_A'))
        self.now = NOW
        self.relay = LiveWebhookRelay(public_host=PUBLIC, grant=GRANT, certificate=f.pem,
                                      certificate_sha256=hashlib.sha256(f.pem).hexdigest())
        self.edge = HTTPServer(('127.0.0.1', 0), mount(self.relay,
                              fixture_sha256=hashlib.sha256(self.body).hexdigest(),
                              deadline=NOW+30, clock=lambda: self.now))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(*f.identity[:2])
        self.edge.socket = ctx.wrap_socket(self.edge.socket, server_side=True)
        t=Thread(target=self.edge.serve_forever,daemon=True)
        t.start()
        self.addCleanup(self.edge.server_close)
        self.addCleanup(t.join, 3)
        self.addCleanup(self.edge.shutdown)
        self.context = ssl.create_default_context(cadata=f.pem.decode())

    def request(self, method='POST', path=PATH, *, body=None, signature=None, **extra):
        headers={'Host':PUBLIC,**extra}
        if method=='POST' and path==PATH:
            body=self.body if body is None else body
            headers.update({'Content-Type':'application/json',
                            'Stripe-Signature':self.sig if signature is None else signature})
        with closing(HTTPSConnection('127.0.0.1',self.edge.server_port, context=self.context,timeout=5)) as c:
            c.request(method,path,body=body,headers=headers)
            with c.getresponse() as r:
                return r.status, dict(r.getheaders()), r.read()

    def rows(self):
        with closing(sqlite3.connect(self.f.f.inbox.path)) as con:
            return con.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]

    def test_authenticated_bytes_and_duplicate(self):
        for expected in (1,1):
            code, headers, payload = self.request()
            self.assertEqual((code,payload,self.rows()),(204,b'',expected))
            self.assertNotIn('Content-Length', headers)
            self.assertEqual(headers['Cache-Control'],'no-store')

    def test_no_receipt_for_wrong_signature_or_other_fixture(self):
        wrong=signed(self.body,key=SANDBOX)[1]
        other, other_sig=signed(event('invoice.paid','evt_B','in_B'))
        self.assertEqual(self.request(signature=wrong)[0],400)
        self.assertEqual(self.request(body=other,signature=other_sig)[0],403)
        self.assertEqual(self.rows(),0)

    def test_closed_routes_and_expired_lease(self):
        for method in ('GET','POST'):
            for path in ('/v1/live/checkout','/v1/live/license','/v1/live/download','/v1/stripe/sandbox/webhook'):
                self.assertEqual(self.request(method,path)[0],503)
        self.assertEqual(self.request('GET','/healthz')[0],200)
        self.now=NOW+30
        self.assertEqual(self.request()[0],503)
        self.assertEqual(self.rows(),0)

    def test_private_credential_cannot_come_from_caller(self):
        self.assertEqual(self.request(**{AUTH:GRANT})[0],400)
        self.assertEqual(self.rows(),0)

    def test_unavailable_receiver_does_not_acknowledge(self):
        self.listener.shutdown()
        self.listener.server_close()
        self.assertEqual(self.request()[0],503)
        self.assertEqual(self.rows(),0)

    def test_mount_refuses_incomplete_or_unbounded_lease(self):
        for expiry in (NOW, NOW+901, True):
            with self.assertRaises(ValueError):
                mount(self.relay,fixture_sha256='1'*64,deadline=expiry,clock=lambda:NOW)
        with self.assertRaises(ValueError):
            mount(self.relay,fixture_sha256='wrong',deadline=NOW+30,clock=lambda:NOW)
