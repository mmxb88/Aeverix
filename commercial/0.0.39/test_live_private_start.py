"""Actual private TLS loopback, synthetic Stripe input, no provider credentials."""
from hashlib import sha256
import io
import socket
import ssl
import threading
from unittest import TestCase
from unittest.mock import patch

from server import live_webhook_relay as relay
from server.live_private_start import DISCOVERY, PrivateLiveListener, make_server, private_address
from server.live_render_runtime import SERVICE
from server.live_webhook_http import PATH, LiveWebhookEndpoint
import test_live_render_runtime as runtime
import test_live_webhook_http as http_fixture
import test_sandbox_receipt_handoff as tls_fixture
from test_live_webhooks import NOW, SANDBOX, event, signed

HOST='commercial.example.invalid'
GRANT='B'*43


class LivePrivateStartTests(TestCase):
    def setUp(self):
        self.f=http_fixture.LiveWebhookHTTPTests()
        self.f.setUp(); self.addCleanup(self.f.doCleanups)
        self.receiver=LiveWebhookEndpoint(self.f.inbox,HOST,clock=lambda:NOW)
        tls_fixture.SandboxRelayTests.setUpClass()
        t=tls_fixture.SandboxRelayTests()
        t.setUp(); self.addCleanup(t.doCleanups)
        self.pem=t.ca.read_bytes()
        self.identity=(t.ca, t.root/'tls.pem', sha256(ssl.PEM_cert_to_DER_cert(self.pem.decode())).hexdigest())
        self.raw,self.signature=signed(event())

    def server(self):
        server=PrivateLiveListener(('127.0.0.1',0),receiver=self.receiver,grant=GRANT,
                                   tls_identity=self.identity)
        thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.03},daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join,3)
        self.addCleanup(server.shutdown)
        p=patch.multiple(relay,PRIVATE_HOST='127.0.0.1',PRIVATE_PORT=server.server_address[1])
        p.start(); self.addCleanup(p.stop)
        return server

    def req(self, *, grant=GRANT, signature=None, path=PATH, host=HOST):
        edge=relay.LiveWebhookRelay(public_host=HOST,grant=grant,certificate=self.pem,
                                    certificate_sha256=sha256(self.pem).hexdigest())
        env={'wsgi.url_scheme':'https','HTTP_HOST':host,'PATH_INFO':path,
             'REQUEST_METHOD':'POST','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(self.raw)),
             'HTTP_STRIPE_SIGNATURE': self.signature if signature is None else signature,
             'wsgi.input':io.BytesIO(self.raw)}
        seen=[]
        self.assertEqual(b''.join(edge(env,lambda s,h:seen.append((int(s[:3]),dict(h))))),b'')
        return seen[0]

    def test_real_tls_relay_ack_is_durable_and_idempotent(self):
        self.server()
        with patch.object(self.f.inbox,'receive',side_effect=OSError('synthetic')):
            self.assertEqual(self.req()[0],503)
        self.assertEqual(self.f.count(),0)
        for _ in range(2):
            status,headers=self.req()
            self.assertEqual(status,204)
            self.assertNotIn('Content-Length',headers)
        self.assertEqual(self.f.count(),1)

    def test_wrong_grant_wrong_stripe_environment_and_checkout_are_closed(self):
        self.server()
        self.assertEqual(self.req(grant='C'*43)[0],403)
        self.assertEqual(self.req(signature=signed(event(),key=SANDBOX)[1])[0],400)
        self.assertEqual(self.req(path='/v1/live/checkout')[0],404)
        self.assertEqual(self.req(host='other.invalid')[0],400)
        self.assertEqual(self.f.count(),0)

    def test_listener_rejects_any_public_bind_and_wrong_certificate_before_open(self):
        with patch('socketserver.TCPServer.server_bind',side_effect=AssertionError('must not bind')):
            for ip,pin in [('0.0.0.0',self.identity[2]),('8.8.8.8',self.identity[2]),('127.0.0.1','0'*64)]:
                with self.subTest(ip=ip), self.assertRaises(ValueError):
                    PrivateLiveListener((ip,0),receiver=self.receiver,grant=GRANT,
                        tls_identity=(*self.identity[:2],pin))

    def test_startup_never_binds_with_partial_state_or_wrong_service(self):
        f=runtime.RenderLiveRuntimeTests(); f.setUp(); self.addCleanup(f.doCleanups)
        full=dict(f.env,RENDER_DISCOVERY_SERVICE=DISCOVERY,
                    AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT=GRANT,AEVRIX_PRIVATE_TLS_DER_SHA256=self.identity[2])
        self.assertEqual(full['RENDER_SERVICE_ID'],SERVICE)
        with patch('server.live_private_start.PrivateLiveListener',side_effect=AssertionError('must not bind')), \
                patch('server.live_private_start.socket.getaddrinfo',side_effect=AssertionError('must not resolve')):
            for env in (full, dict(full,RENDER_SERVICE_ID='other-service'),
                        dict(full,AEVRIX_PRIVATE_BIND_IPV4='0.0.0.0'),
                        dict(full,AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT='')):
                with self.subTest(items=len(env)), self.assertRaises(ValueError):
                    make_server(env,source=f.source,state=f.path)
        self.assertEqual(list(f.path.iterdir()),[])

    @staticmethod
    def dns(*addresses):
        return [(socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',(a,0)) for a in addresses]

    def test_resolves_fresh_address_for_each_start(self):
        f=runtime.RenderLiveRuntimeTests(); f.setUp(); self.addCleanup(f.doCleanups)
        f.stores()
        env=dict(f.env, RENDER_DISCOVERY_SERVICE=DISCOVERY,
                 AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT=GRANT,
                 AEVRIX_PRIVATE_TLS_DER_SHA256=self.identity[2])
        with patch('server.live_private_start.socket.getaddrinfo',
                   side_effect=[self.dns('10.23.4.5'),self.dns('10.23.5.5')]) as dns, \
                patch('server.live_private_start.PrivateLiveListener') as listener:
            for address in ('10.23.4.5','10.23.5.5'):
                make_server(env,source=f.source,state=f.path)
                self.assertEqual(listener.call_args.args,((address,relay.PRIVATE_PORT),))
                self.assertIsInstance(listener.call_args.kwargs['receiver'],LiveWebhookEndpoint)
            self.assertEqual(dns.call_count,2)
            dns.assert_called_with(DISCOVERY,None,socket.AF_INET,socket.SOCK_STREAM)

    def test_ambiguous_nonprivate_and_unknown_discovery_are_refused(self):
        env={'RENDER_DISCOVERY_SERVICE':DISCOVERY}
        with patch('server.live_private_start.socket.getaddrinfo') as dns:
            with self.assertRaises(ValueError):
                private_address({'RENDER_DISCOVERY_SERVICE':'untrusted.invalid'})
            dns.assert_not_called()
            for addresses in ((),('127.0.0.1',),('0.0.0.0',),('100.64.0.1',),
                              ('8.8.8.8',),('10.23.4.5','10.23.5.5')):
                dns.return_value=self.dns(*addresses)
                with self.subTest(addresses=addresses), self.assertRaises(ValueError):
                    private_address(env)
            dns.return_value=self.dns('10.23.4.5','10.23.4.5')
            self.assertEqual(private_address(env),'10.23.4.5')
