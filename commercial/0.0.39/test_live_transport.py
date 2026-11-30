import unittest
from unittest.mock import MagicMock, patch
import sys
import types

from server.live_transport import StripeLiveGET, LiveUnavailable, _NoRedirect, review_live


class LiveTransportTests(unittest.TestCase):
    def setUp(self):
        self.patch = patch('server.live_transport.urllib.request.build_opener')
        self.build = self.patch.start()
        self.addCleanup(self.patch.stop)
        self.get = StripeLiveGET('rk_live_fixture', '2026-09-30.preview')
        self.opener = self.build.return_value
        self.response = self.opener.open.return_value.__enter__.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"object":"fixture"}'

    def test_restricted_live_key_only(self):
        for key in ('rk_test_fixture', 'sk_test_fixture', 'sk_live_fixture', 'pk_live_fixture', '', None, 'rk_live_fixture\n'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                StripeLiveGET(key, '2026-09-30.preview')

    def test_explicit_version(self):
        for version in ('', None, 'latest', '2026-09-30.preview\n'):
            with self.assertRaises(ValueError):
                StripeLiveGET('rk_live_fixture', version)

    def test_five_routes_and_get_only(self):
        routes = [('/v1/subscriptions/sub_A', {}), ('/v1/invoices/in_A', {}),
                  ('/v1/invoice_payments', {'invoice': 'in_A', 'limit': 2}),
                  ('/v1/payment_intents/pi_A', {}), ('/v1/charges/ch_A', {})]
        for path, query in routes:
            self.assertEqual(self.get(path, query, 1), {'object': 'fixture'})
            request = self.opener.open.call_args.args[0]
            self.assertEqual(request.get_method(), 'GET')
            self.assertEqual(request.host, 'api.stripe.com')
            self.assertEqual(request.type, 'https')
            self.assertEqual(request.get_header('Authorization'), 'Bearer rk_live_fixture')
            self.assertEqual(request.get_header('Stripe-version'), '2026-09-30.preview')
            self.assertIsNone(request.data)
        self.assertEqual(self.opener.open.call_count, 5)

    def test_forbidden_routes_and_queries(self):
        for path, query in [('https://evil.invalid', {}), ('/v1/customers', {}),
                            ('/v1/checkout/sessions/cs_live_A', {}), ('/v1/charges/ch_A/../x', {}),
                            ('/v1/charges/ch_A', {'expand': 'x'}), ('/v1/invoice_payments', {}),
                            ('/v1/invoice_payments', {'invoice': 'in_A', 'limit': True}),
                            ('/v1/invoice_payments', {'invoice': 'in_A&x=1', 'limit': 2})]:
            with self.subTest(path=path, query=query), self.assertRaises(LiveUnavailable):
                self.get(path, query, 1)
        self.opener.open.assert_not_called()

    def test_timeout_bounds(self):
        for timeout in (0, -1, 3, True, float('nan')):
            with self.assertRaises(LiveUnavailable):
                self.get('/v1/charges/ch_A', {}, timeout)
        self.opener.open.assert_not_called()

    def test_proxy_and_redirect_denied(self):
        proxy, redirect = self.build.call_args.args
        self.assertEqual(proxy.proxies, {})
        self.assertIsInstance(redirect, _NoRedirect)
        with self.assertRaises(LiveUnavailable):
            redirect.redirect_request(None, None, 302, '', {}, 'https://evil.invalid')

    def test_bad_responses(self):
        for status, raw in [(500, b'{}'), (200, b'[]'), (200, b'not json'), (200, b'x' * (1024 * 1024 + 1))]:
            self.response.status, self.response.read.return_value = status, raw
            with self.assertRaisesRegex(LiveUnavailable, '^Live Stripe lookup failed$'):
                self.get('/v1/charges/ch_A', {}, 1)

    def test_network_error_redacted(self):
        self.opener.open.side_effect = RuntimeError('secret fixture')
        with self.assertRaisesRegex(LiveUnavailable, '^Live Stripe lookup failed$'):
            self.get('/v1/charges/ch_A', {}, 1)

    def test_review_binding_and_no_evidence_export(self):
        fake = types.ModuleType('server.stripe_lookup')
        fake.StripeLookup = MagicMock()
        with patch.dict(sys.modules, {'server.stripe_lookup': fake}):
            result = review_live(key='rk_live_fixture', version='2026-09-30.preview',
                                 price='price_A', product='prod_A', customer='cus_A', subscription='sub_A')
        self.assertEqual(result, 'live_https_review_passed')
        transport, price, product = fake.StripeLookup.call_args.args
        self.assertIs(type(transport), StripeLiveGET)
        self.assertEqual((price, product), ('price_A', 'prod_A'))
        fake.StripeLookup.return_value._evaluate.assert_called_once_with('cus_A', 'sub_A', live_mode=True)
