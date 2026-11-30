from base64 import b64encode
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
import threading
from unittest import TestCase

from server.live_billing_return import COMPLETE, CANCELED
from server.render_live_webhook_edge import HOST, SERVICE, QuietBoundedServer, build
from test_live_private_start import GRANT, LivePrivateStartTests
from test_render_ingress_rehearsal import ENV


class BillingReturnTest(TestCase):
    def setup_edge(self, mode):
        fixture=LivePrivateStartTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        settings=dict(ENV,RENDER_SERVICE_ID=SERVICE,RENDER_EXTERNAL_HOSTNAME=HOST,
            RENDER_EXTERNAL_URL='https://'+HOST,AEVRIX_LIVE_EDGE_MODE=mode,
            AEVRIX_LIVE_EDGE_PUBLIC_ORIGIN='https://'+HOST,
            AEVRIX_LIVE_EDGE_CERT_B64=b64encode(fixture.pem).decode(),
            AEVRIX_LIVE_EDGE_CERT_SHA256=sha256(fixture.pem).hexdigest(),
            AEVRIX_LIVE_EDGE_GRANT=GRANT)
        _,handler,enabled=build(settings)
        self.assertTrue(enabled)
        edge=QuietBoundedServer(('127.0.0.1',0),handler)
        thread=threading.Thread(target=edge.serve_forever,kwargs={'poll_interval':0.03},daemon=True)
        thread.start()
        def stop():
            edge.shutdown()
            thread.join(3)
            edge.server_close()
        self.addCleanup(stop)
        def call(method,path,**headers):
            with closing(HTTPConnection('127.0.0.1',edge.server_port,timeout=3)) as c:
                c.request(method,path,headers={'Host':HOST}|headers)
                with c.getresponse() as r:
                    return r.status,r.headers,r.read()
        return call

    def test_pilot_returns_inert_pages_and_leaves_delivery_closed(self):
        call=self.setup_edge('checkout-operator-pilot')
        for path in (COMPLETE,CANCELED):
            with self.subTest(path=path):
                code,headers,body=call('GET',path,Cookie='irrelevant=example')
                self.assertEqual(code,200)
                self.assertIn(b'href="/v1/signin"',body)
                self.assertNotIn(b'irrelevant',body)
                self.assertIn("form-action 'none'",headers['Content-Security-Policy'])
                self.assertEqual(headers['Cache-Control'],'no-store')
                self.assertNotIn('Location',headers)
                self.assertNotIn('Set-Cookie',headers)
                self.assertEqual(call('HEAD',path)[2],b'')
                self.assertEqual(call('POST',path)[0],405)
        self.assertEqual(call('GET',COMPLETE+'?payment_status=paid')[0],400)
        self.assertEqual(call('GET',COMPLETE,Host='other.example')[0],400)
        self.assertEqual(call('GET',COMPLETE,Authorization='Bearer fixture')[0],400)
        self.assertEqual(call('GET','/v1/live/download')[0],503)

    def test_nonpilot_return_remains_unpublished(self):
        call=self.setup_edge('webhook-only')
        self.assertEqual(call('GET',COMPLETE)[0],404)
