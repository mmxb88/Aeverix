import json
import unittest

from server.live_oidc import LiveIdTokenVerifier
from server.live_oidc_jwks import decode_rs256_keys
import test_live_oidc as fixture


class OidcJwksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.LiveOidcTests.setUpClass()

    def setUp(self):
        self.f=fixture.LiveOidcTests()
        self.f.setUp()
        n=self.f.key.public_key().public_numbers().n
        self.entry=dict(kty='RSA',use='sig',alg='RS256',kid='k1',
                        n=fixture.enc(n.to_bytes(256,'big')),e='AQAB')

    def keys(self,*rows):
        return decode_rs256_keys(json.dumps(dict(keys=rows)).encode())

    def test_loads_configured_signing_key_and_verifies_token(self):
        verifier=LiveIdTokenVerifier(issuer=fixture.ISS,audience=fixture.AUD,keys=self.keys(self.entry))
        self.assertEqual(verifier.verify(self.f.token(),nonce=fixture.NONCE,now=fixture.NOW).subject,'buyer-A')

    def test_wrong_type_private_or_conflicting_key_denied(self):
        for mod in (dict(use='enc'),dict(alg='HS256'),dict(kty='oct'),
                    dict(e='Aw'),dict(d='private'),dict(kid=''),dict(n='AA')):
            with self.subTest(),self.assertRaises(ValueError):
                self.keys(self.entry | mod)
        with self.assertRaises(ValueError):
            self.keys(self.entry,self.entry)

    def test_malformed_duplicate_or_excess_documents_denied(self):
        for raw in (b'{"keys":[],"keys":[]}',b'[]',b'x'*16385,b'{"keys":NaN}'):
            with self.subTest(),self.assertRaises(ValueError):
                decode_rs256_keys(raw)
        with self.assertRaises(ValueError):
            self.keys(*[self.entry | {'kid':str(i)} for i in range(9)])
