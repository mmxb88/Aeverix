from http.client import HTTPConnection
import threading
import unittest

import render_paid_edge_closed as edge


class ClosedEdgeTests(unittest.TestCase):
    def setUp(self):
        self.server=edge.ClosedServer(('127.0.0.1',0),edge.ClosedHandler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.thread.join,2)
        self.addCleanup(self.server.shutdown)

    def request(self,method,path,**headers):
        with request(self.server.server_port) as c:
            c.request(method,path,headers={'Host':edge.HOST,**headers})
            with c.getresponse() as r:
                return r.status,r.read()

    def test_liveness_not_purchase(self):
        self.assertEqual(self.request('GET','/healthz'),(200,edge.HEALTH))
        self.assertEqual(self.request('HEAD','/healthz'),(200,b''))
        for path in ('/v1/live/checkout','/v1/stripe/live/webhook','/v1/stripe/sandbox/webhook',
                     '/v1/live/license','/v1/live/download'):
            self.assertEqual(self.request('POST',path),(503,b''))
        self.assertEqual(self.request('GET','/v1/signin'),(404,b''))

    def test_host_and_framing_refused(self):
        self.assertEqual(self.request('GET','/healthz',Host='other.example'),(400,b''))
        self.assertEqual(self.request('GET','/healthz',**{'Transfer-Encoding':'chunked'}),(400,b''))
        self.assertEqual(self.request('GET','/healthz?x=y'),(404,b''))


from contextlib import closing
def request(port):
    return closing(HTTPConnection('127.0.0.1',port,timeout=2))
