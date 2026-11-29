import base64
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from license_guard import DOMAIN, LicenseError, verify, verify_files


def b64(x): return base64.urlsafe_b64encode(x).rstrip(b'=').decode('ascii')


class TestLicenseGuard(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.now = int(time.time())
        self.cfg = dict(public_key_hex=self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),customer_id='cus_test',subscription_id='sub_test',price_id='price_test',live_mode=False)
        self.claims = dict(customer_id='cus_test',subscription_id='sub_test',price_id='price_test',live_mode=False,issued_at=self.now-10,expires_at=self.now+300)
    def sign(self, raw=None, key=None, **changes):
        data = self.claims | changes
        raw = json.dumps(data,separators=(',',':')).encode() if raw is None else raw
        return b64(raw)+'.'+b64((key or self.key).sign(DOMAIN+raw))
    def denied(self, token, config=None):
        with self.assertRaises(LicenseError): verify(token,self.cfg if config is None else config,self.now)
    def test_valid(self): self.assertEqual(verify(self.sign(),self.cfg,self.now),self.claims)
    def test_wrong_key(self): self.denied(self.sign(key=Ed25519PrivateKey.generate()))
    def test_tamper(self):
        p,s=self.sign().split('.');self.denied(('A' if p[0]!='A' else 'B')+p[1:]+'.'+s)
    def test_wrong_customer(self): self.denied(self.sign(customer_id='cus_other'))
    def test_wrong_subscription(self): self.denied(self.sign(subscription_id='sub_other'))
    def test_wrong_price(self): self.denied(self.sign(price_id='price_other'))
    def test_live_mode(self):
        self.denied(self.sign(live_mode=True));self.denied(self.sign(),self.cfg|{'live_mode':True})
        self.denied(self.sign(live_mode=0))
    def test_expired(self): self.denied(self.sign(expires_at=self.now))
    def test_future(self): self.denied(self.sign(issued_at=self.now+1))
    def test_overlong(self): self.denied(self.sign(expires_at=self.now+86400))
    def test_invalid_time_types(self):
        self.denied(self.sign(issued_at=True));self.denied(self.sign(expires_at=float(self.now+300)))
    def test_noncanonical(self):
        self.denied(self.sign(raw=json.dumps(self.claims).encode()));self.denied(self.sign()+'=')
        self.denied(self.sign(raw=b'{"customer_id":"cus_test",'+json.dumps(self.claims,separators=(',',':')).encode()[1:]))
    def test_invalid_config(self): self.denied(self.sign(),self.cfg|{'extra':1})
    def test_invalid_encoding(self):
        for x in ('','a.b.c','a.☃','a.'+'A'*2048): self.denied(x)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); cfg=p/'trust.json'; tok=p/'license.txt';cfg.write_text(json.dumps(self.cfg));tok.write_text(self.sign())
            cmd=[sys.executable,'advisor.py','example.synthetic.json','--workload','arithmetic','--agents','32','--license-file',str(tok),'--trust-config',str(cfg)]
            a=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(a.returncode,0,a.stderr);self.assertIn('recommendations',json.loads(a.stdout))
            tok.write_text(self.sign(expires_at=self.now-1));a=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(a.returncode,3);self.assertEqual(a.stdout,'')
            tok.unlink();a=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(a.returncode,3);self.assertEqual(a.stdout,'')
            a=subprocess.run(cmd[:-4],capture_output=True,text=True);self.assertEqual(a.returncode,2)
    def test_file_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);cfg=p/'trust';tok=p/'token';cfg.write_text(json.dumps(self.cfg));tok.write_text('x'*2051)
            with self.assertRaises(LicenseError): verify_files(tok,cfg)

if __name__=='__main__': unittest.main()
