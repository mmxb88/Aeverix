"""Exact public HTTP entrypoint and persistent private TLS recipient, no Stripe calls."""
from base64 import b64encode
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
import threading
from unittest import TestCase

from server.live_webhook_http import PATH, LiveWebhookEndpoint
from server.render_live_webhook_edge import Closed, HOST, SERVICE, QuietBoundedServer, build
from server.sandbox_render_edge import PUBLIC
from test_live_private_start import GRANT, LivePrivateStartTests
from test_live_webhooks import NOW, SANDBOX, event, signed
from test_render_ingress_rehearsal import ENV


class RenderLiveWebhookEdgeTests(TestCase):
    def test_only_signed_live_receipts_cross_to_private_disk(self):
        f=LivePrivateStartTests(); f.setUp(); self.addCleanup(f.doCleanups)
        host=HOST
        f.receiver=LiveWebhookEndpoint(f.f.inbox,host,clock=lambda:NOW)
        f.server()
        config=dict(ENV, RENDER_SERVICE_ID=SERVICE, RENDER_EXTERNAL_HOSTNAME=host,
                    RENDER_EXTERNAL_URL='https://'+host, AEVRIX_LIVE_EDGE_MODE='webhook-only',
                    AEVRIX_LIVE_EDGE_PUBLIC_ORIGIN='https://'+host,
                    AEVRIX_LIVE_EDGE_CERT_B64=b64encode(f.pem).decode(),
                    AEVRIX_LIVE_EDGE_CERT_SHA256=sha256(f.pem).hexdigest(),
                    AEVRIX_LIVE_EDGE_GRANT=GRANT)
        self.assertEqual(build(dict(config,AEVRIX_LIVE_STRIPE_READ_KEY='fixture-only')),(10000,Closed,False))
        for origin in ('https://'+PUBLIC, 'https://sandbox.example.invalid', 'https://'+host+'/other',
                       'https://user@'+host, 'http://'+host):
            self.assertEqual(build(dict(config,AEVRIX_LIVE_EDGE_PUBLIC_ORIGIN=origin)),(10000,Closed,False))
        with self.assertRaises(ValueError):
            build(dict(config, RENDER_SERVICE_ID=ENV['RENDER_SERVICE_ID']))
        _,handler,armed=build(config)
        self.assertTrue(armed)
        with QuietBoundedServer(('127.0.0.1',0),handler) as edge:
            thread=threading.Thread(target=edge.serve_forever,kwargs={'poll_interval':0.03},daemon=True)
            thread.start()
            try:
                def call(method,path,body=None,**headers):
                    with closing(HTTPConnection('127.0.0.1',edge.server_port,timeout=3)) as c:
                        c.request(method,path,body=body,headers={'Host':host}|headers)
                        with c.getresponse() as r:
                            r.read()
                            return r.status
                good={'Content-Type':'application/json','Stripe-Signature':f.signature}
                self.assertEqual(call('GET','/healthz'),200)
                self.assertEqual(call('POST',PATH,f.raw,**(good|{'Host':PUBLIC})),400)
                self.assertEqual(call('POST','/v1/live/checkout'),503)
                self.assertEqual(call('GET','/v1/live/download'),503)
                self.assertEqual(call('POST',PATH,f.raw,**(good|{'X-Aevrix-Live-Relay':GRANT})),400)
                self.assertEqual(call('POST',PATH,f.raw,**(good|{'Stripe-Signature':signed(event(),key=SANDBOX)[1]})),400)
                self.assertEqual(f.f.count(),0)
                self.assertEqual(call('POST',PATH,f.raw,**good),204)
                self.assertEqual(call('POST',PATH,f.raw,**good),204)
                self.assertEqual(f.f.count(),1)
            finally:
                edge.shutdown()
                thread.join(3)
