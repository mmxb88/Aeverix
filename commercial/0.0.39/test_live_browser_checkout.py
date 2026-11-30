"""One targeted checkout handoff check; no outbound Stripe calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from server.checkout_binding import AuthenticatedBuyer, CheckoutBinding
from server.live_browser_checkout import BrowserCheckout
from server.live_oidc_http import BuyerSessions, SESSION
from server.stripe_live_create import StripeLiveCheckoutCreate, PRICE, PRODUCT


class BrowserCheckoutTests(TestCase):
    def test_browser_auth_and_durable_same_session_retry(self):
        buyer = AuthenticatedBuyer('a'*64, 'cus_A')
        self._exercise(buyer, BuyerSessions(recheck=lambda b: b == buyer))

    def test_verified_identity_enrolls_one_customer_and_opens_one_unpaid_checkout(self):
        from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject
        from server.live_customer_enrollment import CustomerEnrollment

        issuer = 'https://accounts.google.com'
        audience = 'aevrix-fixture'
        subject = VerifiedSubject(issuer, audience, 'opaque-test-subject')
        with TemporaryDirectory() as tmp:
            directory = LiveBuyerDirectory.create(
                Path(tmp)/'buyers.sqlite', issuer=issuer, audience=audience, key=b'Z'*32)
            enrollment = CustomerEnrollment(directory, permit=lambda _: True)
            enrollment.initialize()
            principal = directory.principal(subject)
            fixture = dict(id='cus_Linked', object='customer', livemode=True,
                           metadata={'project':'aevrix', 'aevrix_principal':principal})
            creates = []
            def create(intent):
                creates.append(intent)
                return fixture
            buyer = enrollment.enroll(subject, create_customer=create, read_customer=lambda _:fixture)
            self.assertEqual(buyer.customer, 'cus_Linked')
            self.assertEqual(enrollment.enroll(subject, create_customer=create,
                                             read_customer=lambda _:fixture), buyer)
            self.assertEqual(len(creates), 1)
            self._exercise(buyer, BuyerSessions(recheck=lambda b: directory.resolve(subject) == b))

    def _exercise(self, buyer, sessions):
        origin = 'https://shop.example.invalid'
        token = sessions.issue(buyer)
        create_hits = []
        read_hits = []
        handoff = 'https://checkout.stripe.com/c/pay/cs_live_A#Opaque'
        state = {}

        def transport(_, path, *, form, idempotency):
            if form:
                self.assertEqual(form['customer'], buyer.customer)
                create_hits.append(idempotency)
                state.update(id='cs_live_A', object='checkout.session', livemode=True,
                             mode='subscription', status='open', payment_status='unpaid',
                             customer=buyer.customer, client_reference_id=idempotency,
                             expires_at=form['expires_at'], currency='usd', amount_subtotal=1900,
                             invoice=None, subscription=None, url=handoff,
                             automatic_tax={'enabled': True}, tax_id_collection={'enabled': True},
                             billing_address_collection='required')
            else:
                read_hits.append(path)
            return state.copy()

        with TemporaryDirectory() as tmp, patch.object(StripeLiveCheckoutCreate, '_perform', transport):
            path = Path(tmp)/'checkout.sqlite'
            CheckoutBinding.create(path, authenticate=lambda: buyer, price=PRICE, product=PRODUCT)
            writer = StripeLiveCheckoutCreate(key='rk_live_fixture', return_origin=origin,
                enabled=True, permit=lambda i: i.customer == buyer.customer)

            def run(endpoint, **overrides):
                result = []
                endpoint({'wsgi.url_scheme':'https', 'HTTP_HOST':'shop.example.invalid',
                          'REQUEST_METHOD':'POST', 'HTTP_ORIGIN':origin,
                          'HTTP_COOKIE':SESSION+'='+token} | overrides,
                         lambda status, headers: result.extend([int(status.split()[0]), dict(headers)]))
                return result

            route = BrowserCheckout(public_origin=origin, sessions=sessions, path=path, writer=writer)
            self.assertEqual(run(route, HTTP_ORIGIN='https://other.invalid')[0], 403)
            self.assertEqual(run(route, HTTP_COOKIE='')[0], 403)
            self.assertEqual(create_hits, [])
            first = run(route)
            self.assertEqual(first[0], 303)
            self.assertEqual(first[1]['Location'], handoff)
            reopened = BrowserCheckout(public_origin=origin, sessions=sessions, path=path, writer=writer)
            self.assertEqual(run(reopened)[1]['Location'], handoff)
            self.assertEqual(len(create_hits), 1)
            self.assertEqual(read_hits, ['/v1/checkout/sessions/cs_live_A']*2)
