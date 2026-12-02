"""No live provider traffic: actual enrollment/directory, mocked transport."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from server.beta import Denied
from server.checkout_binding import AuthenticatedBuyer
from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject, MARKER
from server.live_customer_enrollment import CustomerEnrollment
from server.live_managed_public import PublicManagedAdmission
from server.stripe_checkout import StripeLiveCheckoutRead
from server.stripe_managed_checkout_retrieve import TASKORA_LIVE


class PublicAdmissionTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = LiveBuyerDirectory.create(Path(tmp.name) / 'buyers.sqlite',
            issuer='https://accounts.google.com', audience='synthetic-audience', key=b'Z'*32)
        CustomerEnrollment(self.directory, permit=lambda _: False).initialize()
        self.customers, self.posts, self.account = {}, [], TASKORA_LIVE
        guard = mock.patch.object(StripeLiveCheckoutRead, '_perform',
                                  autospec=True, side_effect=self.transport)
        guard.start()
        self.addCleanup(guard.stop)

    def transport(self, adapter, path, *, form, idempotency):
        if path == '/v1/account' and form is None:
            return dict(object='account', id=self.account)
        if path == '/v1/customers' and form is not None:
            assert adapter._key == 'rk_live_customer_fixture'
            self.posts.append(idempotency)
            principal = form['metadata[' + MARKER + ']']
            row = dict(id='cus_' + principal, object='customer', livemode=True,
                       metadata={MARKER: principal, 'project': 'aevrix'})
            self.customers[row['id']] = row
            return row
        if path.startswith('/v1/customers/') and form is None:
            assert adapter._key == 'rk_live_read_fixture'
            return self.customers[path.split('/')[-1]]
        raise AssertionError('unexpected provider operation')

    def subject(self, value):
        return VerifiedSubject(self.directory.issuer, self.directory.audience, value)

    def public(self, hold=False, **overrides):
        config = dict(directory=self.directory, read_key='rk_live_read_fixture',
            customer_write_key='rk_live_customer_fixture',
            checkout_write_key='rk_live_checkout_fixture', hold=hold)
        return PublicManagedAdmission(**(config | overrides))

    def test_more_than_twenty_public_buyers(self):
        public = self.public()
        self.assertEqual(self.posts, [])
        for n in range(21):
            subject = self.subject('buyer-' + str(n))
            buyer = public.resolve(subject)
            self.assertTrue(public.admit(buyer))
            self.assertEqual(public.resolve(subject), buyer)
        self.assertEqual(len(set(self.posts)), 21)

    def test_hold_allows_existing_buyer_but_not_new(self):
        buyer = self.public().resolve(self.subject('existing'))
        held = self.public(hold=True)
        self.assertEqual(held.resolve(self.subject('existing')), buyer)
        with self.assertRaises(Denied):
            held.resolve(self.subject('new'))
        self.assertEqual(len(self.posts), 1)

    def test_disabled_wrong_identity_and_pair(self):
        public = self.public()
        subject = self.subject('disabled')
        buyer = public.resolve(subject)
        self.assertFalse(public.admit(AuthenticatedBuyer(buyer.principal, 'cus_wrong')))
        self.directory.disable(subject)
        self.assertFalse(public.admit(buyer))
        for identity in (subject, VerifiedSubject('https://invalid.example',
                         self.directory.audience, 'fake'), {'subject': 'fake'}):
            with self.assertRaises(Denied):
                public.resolve(identity)
        self.assertEqual(len(self.posts), 1)

    def test_wrong_account_no_customer_created(self):
        self.account = 'acct_wrong'
        with self.assertRaises(Denied):
            self.public().resolve(self.subject('new'))
        self.assertEqual(self.posts, [])

    def test_no_shared_credentials(self):
        with self.assertRaises(ValueError):
            self.public(customer_write_key='rk_live_checkout_fixture')
