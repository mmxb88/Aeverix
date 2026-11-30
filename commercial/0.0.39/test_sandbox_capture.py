import http.client
import json
import ssl
import threading
import unittest
from unittest.mock import patch
from wsgiref.simple_server import make_server

from server.sandbox_capture import SandboxCapture, ROUTE
import test_audit_tls
import test_sandbox_receipt_handoff
from test_webhooks import SECRET,event


class CaptureTests(unittest.TestCase):
    def setUp(self):
        test_sandbox_receipt_handoff.SandboxRelayTests.setUpClass()
        self.r=test_sandbox_receipt_handoff.SandboxRelayTests()
        self.r.setUp()
        self.addCleanup(self.r.doCleanups)
        self.public=make_server('127.0.0.1',0,lambda e,s:[],handler_class=test_audit_tls.QuietTLSHandler)
        self.addCleanup(self.public.server_close)
        public_origin=f'https://127.0.0.1:{self.public.server_port}'
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version=ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(self.r.ca,self.r.root/'tls.pem')
        self.public.socket=tls.wrap_socket(self.public.socket,server_side=True)
        self.capture=SandboxCapture(external_origin=public_origin,receiver_origin=self.r.origin,
                        receiver_ca=self.r.ca,checkout_session='cs_test_Replay',webhook_secret=SECRET,
                        relay_credential=self.r.token,allow=True, clock=lambda:self.r.clock)
        self.public.set_app(self.capture)
        self.thread=threading.Thread(target=self.public.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join,3)
        self.addCleanup(self.public.shutdown)

    def send(self,*, path=ROUTE, body=None, signature=None, headers=None):
        raw=self.r.body.read_bytes() if body is None else body
        sig=self.r.signature.read_text() if signature is None else signature
        header={'Content-Type':'application/json','Stripe-Signature':sig}
        header.update(headers or {})
        ctx=ssl.create_default_context(cafile=self.r.ca)
        with patch('urllib.request.build_opener',new=self.r.pass_through):
            connection=http.client.HTTPSConnection('127.0.0.1',self.public.server_port,context=ctx,timeout=5)
            try:
                connection.request('POST',path,body=raw,headers=header)
                resp=connection.getresponse()
                self.assertEqual(resp.getheader('Cache-Control'),'no-store')
                return resp.status,resp.read()
            finally:
                connection.close()

    def test_two_hop_tls_commit_fault_then_exact_retry_and_duplicate(self):
        raw=self.r.body.read_bytes()
        signature=self.r.signature.read_text()
        with patch.object(self.r.pilot.inbox,'receive',side_effect=OSError('fixture disk unavailable')):
            self.assertEqual(self.send(),(503,b''))
        self.assertEqual(self.r.rows(),[])
        with patch.object(self.r.pilot,'receipt',wraps=self.r.pilot.receipt) as receipt:
            self.assertEqual(self.send(),(204,b''))
            self.assertEqual(self.send(),(204,b''))
            self.assertEqual(receipt.call_count,2)
            for call in receipt.call_args_list:
                self.assertEqual(call.args[:2],(raw,signature))
        rows=self.r.rows()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][:3],('evt_scoped','checkout.session.completed','cs_test_Replay'))
        self.assertNotIn(raw,self.r.pilot.inbox.path.read_bytes())

    def test_framing_and_signatures_rejected_before_private_egress(self):
        with patch.object(self.r.pilot,'receipt',wraps=self.r.pilot.receipt) as receipt:
            self.assertEqual(self.send(path=ROUTE+'?token=outside'),(400,b''))
            self.assertEqual(self.send(headers={'Authorization':'Bearer '+'X'*43}),(400,b''))
            self.assertEqual(self.send(headers={'Content-Encoding':'gzip'}),(400,b''))
            self.assertEqual(self.send(signature='t=1,v1='+'0'*64),(403,b''))
            clone=json.dumps(json.loads(self.r.body.read_bytes()),separators=(',',':')).encode()
            self.assertEqual(self.send(body=clone),(403,b''))
            self.r.record(event('evt_other','cs_test_Other'))
            self.assertEqual(self.send(),(403,b''))
            self.r.record(dict(event('evt_live','cs_test_Replay'),livemode=True))
            self.assertEqual(self.send(),(403,b''))
            self.assertEqual(receipt.call_count,0)
        self.assertEqual(self.r.rows(),[])
        response=[]
        self.capture({'PATH_INFO':ROUTE,'wsgi.url_scheme':'http','HTTP_HOST':self.capture.host,
                      'HTTP_X_FORWARDED_PROTO':'https'},lambda code,fields:response.append(code))
        self.assertEqual(response,['400 Bad Request'])
