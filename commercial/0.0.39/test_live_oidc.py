import base64
import json
from pathlib import Path
import tempfile
import unittest

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from server.beta import Denied
from server.live_buyer_identity import LiveBuyerDirectory, MARKER
from server.live_oidc import LiveIdTokenVerifier

ISS, AUD, NOW = 'https://id.example.test', 'aevrix-test', 2000000000
NONCE = 'R' * 43


def enc(value):
    return base64.urlsafe_b64encode(value).decode().rstrip('=')


class LiveOidcTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.verifier = LiveIdTokenVerifier(issuer=ISS, audience=AUD,
                                             keys={'k1': self.key.public_key()})
        self.claims = dict(iss=ISS, aud=AUD, sub='buyer-A', iat=NOW-1,
                           exp=NOW+120, nonce=NONCE)
        self.header = dict(alg='RS256', kid='k1')

    def token(self, *, header=None, payload=None, key=None):
        raw = json.dumps(self.claims).encode() if payload is None else payload
        h = self.header if header is None else header
        signing = enc(json.dumps(h).encode()) + '.' + enc(raw)
        signature = (self.key if key is None else key).sign(
            signing.encode(), padding.PKCS1v15(), hashes.SHA256())
        return signing + '.' + enc(signature)

    def verify(self, token=None, nonce=NONCE):
        return self.verifier.verify(self.token() if token is None else token,
                                    nonce=nonce, now=NOW)

    def test_binds_exact_verified_subject_to_customer_directory(self):
        with tempfile.TemporaryDirectory() as root:
            directory = LiveBuyerDirectory.create(Path(root)/'buyers.sqlite',
                                                  issuer=ISS, audience=AUD, key=b'K'*32)
            identity = self.verify()
            principal = directory.principal(identity)
            directory.enrol(identity, 'cus_test', read_customer=lambda _:
                            dict(id='cus_test', object='customer', livemode=True,
                                 metadata={MARKER: principal}))
            self.assertEqual(directory.resolve(identity).customer, 'cus_test')
            self.claims['sub'] = 'buyer-B'
            with self.assertRaises(Denied):
                directory.resolve(self.verify())

    def test_invalid_headers_and_unpinned_keys_denied(self):
        for header in (dict(alg='none', kid='k1'), dict(alg='HS256', kid='k1'),
                       dict(alg='RS256', kid='unknown'),
                       dict(alg='RS256', kid='k1', jku='https://invalid.test'),
                       dict(alg='RS256', kid='k1', typ='at+jwt')):
            with self.subTest(header=header), self.assertRaises(Denied):
                self.verify(self.token(header=header))
        with self.assertRaises(Denied):
            self.verify(self.token(key=self.other))

    def test_exact_claims_only(self):
        for bad in (dict(iss=ISS+'/'), dict(aud=[AUD, 'other']),
                    dict(aud='other'), dict(azp='other'), dict(exp=NOW),
                    dict(iat=NOW-301), dict(iat=NOW+31), dict(nbf=NOW+31),
                    dict(iat=NOW+25, nbf=NOW, exp=NOW+1), dict(exp=NOW+3601), dict(sub=''), dict(sub=True),
                    dict(iat=True), dict(nbf=None), dict(nonce='A'*43)):
            with self.subTest(bad=bad), self.assertRaises(Denied):
                self.verify(self.token(payload=json.dumps(self.claims | bad).encode()))
        self.claims['aud'] = [AUD]
        self.assertEqual(self.verify().subject, 'buyer-A')

    def test_duplicate_and_oversize_denied(self):
        duplicate = json.dumps(self.claims)[:-1] + ', "sub":"buyer-B"}'
        for bad in (self.token(payload=duplicate.encode()), 'x'*16385,
                    self.token()+'=', self.token().replace('.', '..', 1),
                    self.token(payload=b'{"x":NaN}')):
            with self.subTest(), self.assertRaises(Denied):
                self.verify(bad)
        with self.assertRaises(Denied):
            self.verify(nonce='W'*43)

    def test_pilot_email_requires_signed_verified_gmail_claim(self):
        self.claims.update(email='Operator.Fixture@gmail.com',email_verified=True)
        self.assertIsNone(self.verify().verified_pilot_email)
        self.verifier=LiveIdTokenVerifier(issuer=ISS,audience=AUD,
            keys={'k1':self.key.public_key()},pilot_email=True)
        self.assertEqual(self.verify().verified_pilot_email,'operator.fixture@gmail.com')
        for changes in (dict(email_verified=False),dict(email_verified='true'),
                        dict(email='operator@elsewhere.com'),dict(email='operator@gmail.com.evil.test')):
            with self.assertRaises(Denied):
                self.verify(self.token(payload=json.dumps(self.claims|changes).encode()))
        with self.assertRaises(Denied):
            self.verify(self.token(key=self.other))
