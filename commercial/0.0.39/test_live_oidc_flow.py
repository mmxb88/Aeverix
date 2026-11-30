import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from cryptography.hazmat.primitives.asymmetric import rsa

from server.beta import Denied
from server.live_buyer_identity import LiveBuyerDirectory, MARKER, VerifiedSubject
from server.live_oidc import LiveIdTokenVerifier
from server.live_oidc_flow import COOKIE, TTL, LiveOidcFlow
import test_live_oidc as fixture


class LiveOidcFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        local = tempfile.TemporaryDirectory()
        self.addCleanup(local.cleanup)
        self.verifier = LiveIdTokenVerifier(issuer=fixture.ISS, audience=fixture.AUD,
                                             keys={'k1': self.key.public_key()})
        self.directory = LiveBuyerDirectory.create(Path(local.name)/'buyers.sqlite',
                      issuer=fixture.ISS, audience=fixture.AUD, key=b'D'*32)
        identity = VerifiedSubject(fixture.ISS, fixture.AUD, 'buyer-A')
        principal = self.directory.principal(identity)
        self.directory.enrol(identity, 'cus_test', read_customer=lambda _:
            dict(id='cus_test', object='customer', livemode=True,
                 metadata={MARKER: principal}))
        self.signer = fixture.LiveOidcTests()
        self.signer.key = self.key
        self.signer.claims = dict(iss=fixture.ISS, aud=fixture.AUD, sub='buyer-A',
                                  iat=fixture.NOW-1, exp=fixture.NOW+120)
        self.signer.header = dict(alg='RS256', kid='k1')
        self.tick = 0
        self.calls = []
        self.flow = self.new_flow()

    def new_flow(self):
        return LiveOidcFlow(token_verifier=self.verifier, directory=self.directory,
                            authorize_url=fixture.ISS+'/authorize',
                            redirect_uri='https://shop.example.test/oidc/callback',
                            exchange_code=self.exchange, monotonic=lambda: self.tick,
                            utc=lambda: fixture.NOW)

    def exchange(self, **args):
        self.calls.append(args)
        return self.signer.token()

    def begin(self):
        start = self.flow.begin()
        q = {k: v[0] for k,v in parse_qs(urlsplit(start.location).query).items()}
        cookie = start.set_cookie.split(';')[0].split('=',1)[1]
        self.signer.claims['nonce'] = q['nonce']
        return start,q,cookie

    def finish(self, q, cookie):
        return self.flow.finish(state=q['state'], browser_cookie=cookie, code='code-1')

    def test_authorization_and_exchange_bound_to_client_callback_and_pkce(self):
        start, q, cookie = self.begin()
        self.assertEqual(q['response_type'], 'code')
        self.assertEqual(q['code_challenge_method'], 'S256')
        self.assertEqual(q['scope'], 'openid')
        self.assertTrue(start.set_cookie.startswith(COOKIE+'='))
        self.assertIn('; Path=/; Secure; HttpOnly; SameSite=Lax;', start.set_cookie)
        self.assertEqual(len({cookie, q['state'], q['nonce']}), 3)
        self.assertNotIn(cookie, start.location)
        self.assertEqual(self.finish(q,cookie).customer, 'cus_test')
        request = self.calls[0]
        self.assertEqual(request['client_id'], q['client_id'])
        self.assertEqual(request['redirect_uri'], q['redirect_uri'])
        digest = hashlib.sha256(request['code_verifier'].encode()).digest()
        self.assertEqual(q['code_challenge'], base64.urlsafe_b64encode(digest).decode().rstrip('='))
        self.assertNotIn(request['code_verifier'], start.location)

    def test_wrong_browser_does_not_spend_state_correct_browser_spends_once(self):
        _, q, cookie = self.begin()
        with self.assertRaises(Denied): self.finish(q, 'z'*43)
        self.assertEqual(self.calls, [])
        self.finish(q, cookie)
        with self.assertRaises(Denied): self.finish(q, cookie)
        self.assertEqual(len(self.calls), 1)

    def test_concurrent_callbacks_pass_at_most_once(self):
        _, q, cookie = self.begin()
        def attempt():
            try: return self.finish(q,cookie).customer
            except Denied: return None
        with ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(attempt) for _ in range(2)]
            self.assertCountEqual([f.result() for f in futures], ['cus_test', None])
        self.assertEqual(len(self.calls), 1)

    def test_signed_wrong_nonce_spends_state_without_login(self):
        _, q, cookie = self.begin()
        self.signer.claims['nonce'] = 'X'*43
        with self.assertRaises(Denied): self.finish(q,cookie)
        self.signer.claims['nonce'] = q['nonce']
        with self.assertRaises(Denied): self.finish(q,cookie)
        self.assertEqual(len(self.calls), 1)

    def test_restart_expiry_and_capacity_fail_closed(self):
        _, q, cookie = self.begin()
        replacement = self.new_flow()
        with self.assertRaises(Denied):
            replacement.finish(state=q['state'], browser_cookie=cookie, code='code-1')
        with patch('server.live_oidc_flow.MAX_PENDING', 1):
            with self.assertRaises(Denied): self.flow.begin()
            self.tick = TTL
            _, nextq, nextcookie = self.begin()
        with self.assertRaises(Denied): self.finish(q,cookie)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.finish(nextq,nextcookie).customer, 'cus_test')

    def test_exchange_that_outlasts_pre_auth_state_is_denied(self):
        _, q, cookie = self.begin()
        def slow(**args):
            self.tick = TTL
            return self.exchange(**args)
        with patch.object(self.flow, '_exchange', slow):
            with self.assertRaises(Denied): self.finish(q,cookie)
        with self.assertRaises(Denied): self.finish(q,cookie)
        self.assertEqual(len(self.calls), 1)
