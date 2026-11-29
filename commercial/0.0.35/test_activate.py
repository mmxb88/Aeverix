import base64
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from license_guard import DOMAIN, verify_files
from activate import activate


def b64(x): return base64.urlsafe_b64encode(x).rstrip(b'=').decode('ascii')


class ActivationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        p=Path(self.tmp.name); self.trust=p/'trust.json'; self.out=p/'license.txt'
        self.out.write_text('previous')
        key=Ed25519PrivateKey.generate(); now=int(time.time())
        cfg=dict(public_key_hex=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),customer_id='cus_test',subscription_id='sub_test',price_id='price_test',live_mode=False)
        self.trust.write_text(json.dumps(cfg))
        claims={k:cfg[k] for k in ('customer_id','subscription_id','price_id','live_mode')}; claims.update(issued_at=now-1,expires_at=now+300)
        raw=json.dumps(claims,separators=(',',':')).encode()
        self.token=b64(raw)+'.'+b64(key.sign(DOMAIN+raw));self.invitation=b64(bytes(range(32)))
        self.response=json.dumps({'license':self.token}).encode(); self.status=200; self.cache='no-store'; self.mime='application/json'; self.calls=[]
        test=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a): pass
            def do_POST(self):
                test.calls.append((self.path,self.headers.get('Authorization'),self.headers.get('Content-Length')))
                self.send_response(test.status);self.send_header('Content-Type',test.mime);self.send_header('Cache-Control',test.cache);self.send_header('Location','/redirected');self.end_headers();self.wfile.write(test.response)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
        self.url=f'http://127.0.0.1:{self.server.server_port}/v1/license'
    def run_activation(self): activate(self.url,self.invitation,self.trust,self.out)
    def denied(self):
        with self.assertRaises((OSError,ValueError)): self.run_activation()
        self.assertEqual(self.out.read_text(),'previous')
    def test_success(self):
        self.run_activation(); self.assertEqual(self.out.read_text(),self.token+'\n');self.assertEqual(verify_files(self.out,self.trust)['customer_id'],'cus_test');self.assertEqual(self.calls,[('/v1/license','Bearer '+self.invitation,'0')])
    def test_bad_signature(self): self.response=b'{"license":"a.b"}';self.denied()
    def test_unauthorized(self): self.status=401;self.denied()
    def test_redirect(self): self.status=307;self.denied();self.assertEqual(len(self.calls),1)
    def test_oversize(self): self.response=b'x'*4097;self.denied()
    def test_missing_no_store(self): self.cache='public';self.denied()
    def test_wrong_mime(self): self.mime='text/plain';self.denied()
    def test_duplicate_field(self): self.response=b'{"license":"x","license":"y"}';self.denied()
    def test_non_loopback(self): self.url='https://example.invalid/v1/license';self.denied();self.assertFalse(self.calls)
    def test_bad_invitation(self): self.invitation='invalid';self.denied();self.assertFalse(self.calls)
    def test_trust_not_overwritten(self):
        before=self.trust.read_bytes()
        with self.assertRaises(ValueError):activate(self.url,self.invitation,self.trust,self.trust)
        self.assertEqual(self.trust.read_bytes(),before)

if __name__=='__main__':unittest.main()
