import hashlib
import http.client
import io
import socket
import ssl
import threading
import time
import unittest
from unittest.mock import patch

from server.sandbox_capture import SandboxCapture, ROUTE as CAPTURE
from server.sandbox_receipt_handoff import PrivateReceiptPush, ROUTE as INBOX
from server.sandbox_listener import SandboxListener, _request, InvalidRequest
import test_sandbox_receipt_handoff
from test_webhooks import SECRET


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]


class Memory:
    def __init__(self,data):
        self._f=io.BytesIO(data)
    def settimeout(self,_): pass
    def recv(self,size): return self._f.read(size)


class StrictListenerTests(unittest.TestCase):
    def managed(self,server):
        t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.05},daemon=True)
        t.start()
        self.addCleanup(server.server_close)
        self.addCleanup(t.join,3)
        self.addCleanup(server.shutdown)
        return server

    def test_tls_listener_to_tls_listener_with_ack_after_commit(self):
        test_sandbox_receipt_handoff.SandboxRelayTests.setUpClass()
        r=test_sandbox_receipt_handoff.SandboxRelayTests()
        r.setUp()
        self.addCleanup(r.doCleanups)
        cert=r.ca
        pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
        identity=(cert,r.root/'tls.pem',pin)
        a,b=port(),port()
        while a==b: b=port()
        host_a,host_b=f'127.0.0.1:{a}',f'127.0.0.1:{b}'
        public,private='https://'+host_a,'https://'+host_b
        sink=PrivateReceiptPush(r.pilot,external_origin=private,permit_path=r.permit,
                                webhook_secret=SECRET,allow=True)
        capture=SandboxCapture(external_origin=public,receiver_origin=private,
                       receiver_ca=cert,checkout_session='cs_test_Replay',webhook_secret=SECRET,
                       relay_credential=r.token,allow=True,clock=lambda:r.clock)
        with self.assertRaisesRegex(ValueError,'pin mismatch'):
            SandboxListener(('127.0.0.1',0),app=sink,route=INBOX,host=host_b,
                            tls_identity=(cert,r.root/'tls.pem','0'*64))
        self.managed(SandboxListener(('127.0.0.1',b),app=sink,route=INBOX,host=host_b,tls_identity=identity))
        self.managed(SandboxListener(('127.0.0.1',a),app=capture,route=CAPTURE,host=host_a,tls_identity=identity))
        def send():
            c=http.client.HTTPSConnection('127.0.0.1',a,context=ssl.create_default_context(cafile=cert),timeout=5)
            try:
                with patch('urllib.request.build_opener',new=r.pass_through):
                    c.request('POST',CAPTURE,body=r.body.read_bytes(),
                       headers={'Content-Type':'application/json','Stripe-Signature':r.signature.read_text()})
                    resp=c.getresponse()
                    self.assertEqual(resp.getheader('Content-Length'),None if resp.status==204 else '0')
                    return resp.status,resp.read()
            finally:
                c.close()
        with patch.object(r.pilot.inbox,'receive',side_effect=OSError('fixture write fail')):
            self.assertEqual(send(),(503,b''))
        self.assertEqual(r.rows(),[])
        self.assertEqual(send(),(204,b''))
        self.assertEqual(send(),(204,b''))
        self.assertEqual(len(r.rows()),1)

    def test_neutral_parser_rejects_duplicate_and_noncanonical_request_fields(self):
        start=b'POST '+CAPTURE.encode()+b' HTTP/1.1\r\n'
        host=b'Host: pilot.test\r\n'
        fields=b'Content-Type: application/json\r\nStripe-Signature: t=1,v1=abc\r\nContent-Length: 2\r\n'
        def parse(data):
            return _request(Memory(data),time.monotonic()+1,CAPTURE,'pilot.test')
        normal=parse(start+host+fields+b'\r\n{}')
        self.assertEqual(normal['wsgi.input'].read(),b'{}')
        self.assertEqual(normal['wsgi.url_scheme'],'https')
        for data in (
            start+host+host+fields+b'\r\n{}',
            start+host+fields+b'Content-Length: 2\r\n\r\n{}',
            start+host+fields+b'Stripe-Signature: t=1,v1=abc\r\n\r\n{}',
            start+host+fields+b'X-Forwarded-Proto: https\r\n\r\n{}',
            start+host+fields+b'Transfer-Encoding: identity\r\n\r\n{}',
            start+host+fields.replace(b'Length: 2',b'Length: 02')+b'\r\n{}',
            start+host+fields+b'\r\n{',
            start+host+fields+b'\r\n{}x',
            start.replace(CAPTURE.encode(),CAPTURE.encode()+b'?bad=1')+host+fields+b'\r\n{}',
        ):
            with self.assertRaises(InvalidRequest):
                parse(data)

    def test_sidecar_explicit_loopback_and_hard_transport_timeout(self):
        app_entered,allow_finish=threading.Event(),threading.Event()
        self.addCleanup(allow_finish.set)
        def app(env,start):
            self.assertEqual(env['wsgi.url_scheme'],'https')
            app_entered.set()
            allow_finish.wait(2)
            start('204 No Content',[])
            return [b'']
        kw=dict(app=app,route=CAPTURE,host='pilot.test')
        for address,flags in ((('127.0.0.1',0),{}),(('0.0.0.0',0),{'trust_local_edge':True})):
            with self.assertRaises(ValueError):
                SandboxListener(address,**kw,**flags)
        proof='X'*43
        server=self.managed(SandboxListener(('127.0.0.1',0),**kw,trust_local_edge=True,
                            edge_proof_sha256=hashlib.sha256(proof.encode()).hexdigest(),deadline=0.25))
        with socket.create_connection(server.server_address,timeout=1) as invalid:
            invalid.sendall(('POST '+CAPTURE+' HTTP/1.1\r\nHost: pilot.test\r\n'
                             'Content-Type: application/json\r\nStripe-Signature: t=1,v1=abc\r\n'
                             'Content-Length: 2\r\n\r\n{}').encode())
            self.assertTrue(invalid.recv(1024).startswith(b'HTTP/1.1 403 '))
        self.assertFalse(app_entered.is_set())
        with socket.create_connection(server.server_address,timeout=1) as s:
            start=time.monotonic()
            s.sendall(('POST '+CAPTURE+' HTTP/1.1\r\nHost: pilot.test\r\n'
                       'Content-Type: application/json\r\nStripe-Signature: t=1,v1=abc\r\n'
                       'X-Aevrix-Edge-Proof: '+proof+'\r\nContent-Length: 2\r\n\r\n{}').encode())
            self.assertTrue(app_entered.wait(1))
            self.assertEqual(s.recv(1024),b'')
            self.assertLess(time.monotonic()-start,0.8)
        allow_finish.set()
