import base64
import json
import unittest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import DOMAIN, LicenseError, verify
from live_license import LIVE_DOMAIN, verify_live

def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()

class LiveLicenseTests(unittest.TestCase):
    def setUp(self):
        self.key=Ed25519PrivateKey.generate()
        self.claims=dict(customer_id='cus_fixture',subscription_id='sub_fixture',price_id='price_fixture',
                         live_mode=True,issued_at=100,expires_at=200)
        self.trust=dict(public_key_hex=self.key.public_key().public_bytes(
            serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex(),
            **{k:self.claims[k] for k in ('customer_id','subscription_id','price_id','live_mode')})
    def token(self,domain=LIVE_DOMAIN,payload=None,**changes):
        body=payload if payload is not None else json.dumps(dict(self.claims,**changes),separators=(',',':')).encode()
        return b64(body)+'.'+b64(self.key.sign(domain+body))
    def denied(self,token,trust=None,now=150):
        with self.assertRaises(LicenseError): verify_live(token,self.trust if trust is None else trust,now)
    def test_correct_live_contract(self):
        self.assertEqual(verify_live(self.token(), self.trust, 150), self.claims)
    def test_sandbox_signature_rejected_even_with_same_key(self):
        self.denied(self.token(DOMAIN))
    def test_sandbox_client_never_accepts_live_domain(self):
        with self.assertRaises(LicenseError):
            verify(self.token(live_mode=False),dict(self.trust,live_mode=False),150)
    def test_mixed_mode_values_fail_closed(self):
        for v in (False,1,'true',None):
            with self.subTest(v=v):
                self.denied(self.token(live_mode=v)); self.denied(self.token(),dict(self.trust,live_mode=v))
    def test_identity_and_expiration(self):
        self.denied(self.token(subscription_id='sub_other'));self.denied(self.token(price_id='price_other'))
        self.denied(self.token(),now=200);self.denied(self.token(issued_at=151));self.denied(self.token(expires_at=86501))
    def test_duplicates_and_noncanonical(self):
        self.denied(self.token(payload=b'{"live_mode":true,"live_mode":false}'))
        self.denied(self.token(payload=json.dumps(self.claims).encode()))
    def test_wrong_key(self):
        another=Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
        self.denied(self.token(),dict(self.trust,public_key_hex=another.hex()))
