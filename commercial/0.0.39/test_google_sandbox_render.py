import http.client
import threading
import unittest

from server.gateway import Gateway
from server.google_sandbox_relay import AUTH, PUBLIC_HOST
from server.google_sandbox_render import lease, mount
from server.live_oidc_http import START
from server.sandbox_render_edge import QuietServer, ROUTE


class GoogleRenderHarness(unittest.TestCase):
    def setUp(self):
        self.tick=100
        self.calls=[]
        def capture(env,start):
            self.calls.append(env)
            return Gateway.reply(start,200)
        self.srv=QuietServer(('127.0.0.1',0),mount(capture,deadline=110,clock=lambda:self.tick))
        self.addCleanup(self.srv.server_close)
        t=threading.Thread(target=self.srv.serve_forever,daemon=True)
        t.start()
        self.addCleanup(t.join,3)
        self.addCleanup(self.srv.shutdown)

    def request(self,path,method='GET',**headers):
        conn=http.client.HTTPConnection('127.0.0.1',self.srv.server_port,timeout=2)
        try:
            conn.request(method,path,headers={'Host':PUBLIC_HOST,**headers})
            r=conn.getresponse()
            return r.status,r.read()
        finally:
            conn.close()

    def test_expired_pilot_blocks_new_requests_keeps_health_and_webhook_disarmed(self):
        self.assertEqual(self.request(START),(200,b''))
        self.tick=110
        self.assertEqual(self.request(START),(503,b''))
        self.assertEqual(self.request('/healthz')[0],200)
        self.assertEqual(self.request(ROUTE,'POST'),(503,b''))
        self.assertEqual(len(self.calls),1)

    def test_no_unexpected_routes_or_public_relay_grant(self):
        self.assertEqual(self.request('/v1/checkout')[0],404)
        self.assertEqual(self.request(START,**{AUTH:'a'*43})[0],400)
        self.assertEqual(self.request(START+'?client=wrong')[0],400)
        self.assertEqual(self.request(START,'POST')[0],400)
        self.assertEqual(self.calls,[])

    def test_lease_cannot_be_extended_by_restart(self):
        self.assertEqual(lease('2000000300',lambda:2000000000),2000000300)
        for val in ('2000000000','2000001801','02000000000',None):
            with self.subTest(),self.assertRaises(ValueError):
                lease(val,lambda:2000000000)
