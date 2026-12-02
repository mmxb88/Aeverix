"""Offline identities and SQLite only: no calls to Google, Stripe, or Checkout."""
import json
from pathlib import Path
import tempfile
import unittest

from server.beta import Denied
from server.checkout_binding import AuthenticatedBuyer
from server.live_buyer_identity import MARKER, LiveBuyerDirectory, VerifiedSubject
from server.live_cohort import LiveCohort


class CohortTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = LiveBuyerDirectory.create(Path(work.name) / "buyers.sqlite",
            issuer="https://accounts.google.com", audience="synthetic-audience", key=b"Z"*32)
        self.alice = VerifiedSubject(self.directory.issuer, self.directory.audience, "alice")
        self.bob = VerifiedSubject(self.directory.issuer, self.directory.audience, "bob")
        self.a = self.directory.principal(self.alice)
        self.b = self.directory.principal(self.bob)
        self.rows = [
            {"principal": self.a, "customer": "cus_A", "market": "CA"},
            {"principal": self.b, "customer": "cus_B", "market": "US"},
        ]
        self.calls = []

    def read(self, customer):
        self.calls.append(customer)
        principal = {"cus_A": self.a, "cus_B": self.b}[customer]
        return dict(id=customer, object="customer", livemode=True, metadata={MARKER: principal})

    def cohort(self, *, rows=None, markets=None, reader=None):
        return LiveCohort.from_json(directory=self.directory, read_customer=reader,
                     raw=json.dumps(dict(markets=["CA","US"] if markets is None else markets,
                                         entries=self.rows if rows is None else rows)))

    def test_known_subject_bound_to_exact_customer_once(self):
        cohort = self.cohort(reader=self.read)
        self.assertEqual(cohort.resolve(self.alice), AuthenticatedBuyer(self.a,"cus_A"))
        self.assertEqual(cohort.resolve(self.bob), AuthenticatedBuyer(self.b,"cus_B"))
        self.assertEqual(cohort.resolve(self.alice), AuthenticatedBuyer(self.a,"cus_A"))
        self.assertEqual(self.calls,["cus_A","cus_B"])
        self.assertFalse(cohort.admit(AuthenticatedBuyer(self.a,"cus_B")))

    def test_does_not_infer_admission_by_email(self):
        cohort = self.cohort(reader=self.read)
        outsider = VerifiedSubject(self.directory.issuer, self.directory.audience,
                                   "outsider", "alice@example.com")
        with self.assertRaises(Denied):
            cohort.resolve(outsider)
        with self.assertRaises(Denied):
            cohort.resolve(VerifiedSubject(self.directory.issuer, "wrong-client", "alice"))
        self.assertEqual(self.calls,[])

    def test_no_admission_when_disabled_or_market_removed(self):
        cohort = self.cohort(reader=self.read)
        buyer = cohort.resolve(self.alice)
        reduced = self.cohort(rows=self.rows[1:], markets=["US"], reader=self.read)
        self.assertFalse(reduced.admit(buyer))
        self.assertTrue(self.directory.disable(self.alice))
        self.assertFalse(cohort.admit(buyer))
        with self.assertRaises(Denied):
            cohort.resolve(self.alice)

    def test_configuration_fails_closed(self):
        for markets, rows in [([],self.rows), (["CA"], self.rows),
                             (["CA","US"], [self.rows[0],self.rows[0]])]:
            with self.assertRaises(ValueError):
                self.cohort(markets=markets, rows=rows)
        with self.assertRaises(ValueError):
            LiveCohort.from_json(directory=self.directory, raw='{"markets":[],"markets":[],"entries":[]}')
        with self.assertRaises(Denied):
            self.cohort().resolve(self.alice)

    def test_wrong_provider_binding_refused(self):
        wrong = lambda c: dict(id=c, object="customer", livemode=True,
                               metadata={MARKER:self.b})
        with self.assertRaises(Denied):
            self.cohort(reader=wrong).resolve(self.alice)
        self.assertFalse(self.cohort().admit(AuthenticatedBuyer(self.a,"cus_A")))
