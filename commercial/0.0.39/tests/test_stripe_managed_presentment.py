"""Offline validation of static provider-shaped dictionaries only."""
import unittest
from server.beta import Denied
from server.stripe_managed_presentment import (
    Presentment, checkout_presentment, payment_intent_presentment, reconcile_presentment,
)

MANAGED = {"enabled": True}


def checkout(**overrides):
    return {
        "object": "checkout.session", "livemode": True, "currency": "usd", "mode": "subscription",
        "status": "complete", "payment_status": "paid", "managed_payments": MANAGED,
        "amount_subtotal": 1900, "amount_total": 2130,
    } | overrides


def intent(**overrides):
    return {
        "object": "payment_intent", "livemode": True, "currency": "usd", "status": "succeeded",
        "managed_payments": MANAGED, "amount": 2130, "amount_received": 2130,
    } | overrides


def local(currency, amount):
    return {"presentment_currency": currency, "presentment_amount": amount}


class ManagedPresentmentTests(unittest.TestCase):
    def test_checkout_distinguishes_price_tax_and_localized_total(self):
        row = checkout(presentment_details=local("jpy", 3199))
        self.assertEqual(checkout_presentment(row, expected_total=2130), Presentment(2130, "jpy", 3199))
        with self.assertRaises(Denied):
            checkout_presentment(row, expected_total=3199)

    def test_no_adaptive_values_and_open_total_optional(self):
        self.assertEqual(checkout_presentment(checkout()), Presentment(2130, None, None))
        opened = checkout(status="open", payment_status="unpaid", amount_total=None)
        self.assertEqual(checkout_presentment(opened), Presentment(None, None, None))
        with self.assertRaises(Denied):
            reconcile_presentment(opened, intent())

    def test_live_exact_mode_subtotal_and_total_required(self):
        for changes in ({"livemode": False}, {"livemode": 1}, {"currency": "cad"},
                        {"managed_payments": {"enabled": 1}}, {"managed_payments": {"enabled": False}},
                        {"amount_subtotal": 1899}, {"amount_subtotal": 1900.0}, {"amount_total": None},
                        {"amount_total": 1899}, {"amount_total": 2**31}, {"mode": "payment"},
                        {"status": "expired"}, {"payment_status": "unpaid"}):
            with self.subTest(changes=changes), self.assertRaises(Denied):
                checkout_presentment(checkout(**changes))

    def test_presentment_exact_field_types_positive_and_consistent(self):
        for value in ([], {}, local("CAD", 2900), local("usd", 2129), local("cad", True),
                      local("cad", 0), local("cad", 2**31), local("cad", None),
                      {"presentment_currency": "cad"}):
            with self.subTest(value=value), self.assertRaises(Denied):
                checkout_presentment(checkout(presentment_details=value))
        self.assertEqual(checkout_presentment(checkout(presentment_details=local("usd", 2130))),
                         Presentment(2130, "usd", 2130))

    def test_paid_capture_retains_exact_integration_amount(self):
        issue = intent(presentment_details=local("cad", 2850))
        self.assertEqual(payment_intent_presentment(issue, expected_total=2130), Presentment(2130, "cad", 2850))
        for changes in ({"currency": "cad"}, {"amount_received": 2000}, {"status": "processing"},
                        {"livemode": False}, {"managed_payments": None}):
            with self.assertRaises(Denied):
                payment_intent_presentment(intent(**changes), expected_total=2130)

    def test_original_same_evidence_or_optional_absence(self):
        localized = local("cad", 2850)
        row = checkout(presentment_details=localized)
        self.assertEqual(reconcile_presentment(row, intent()), Presentment(2130, "cad", 2850))
        self.assertEqual(reconcile_presentment(row, intent(presentment_details=localized)),
                         Presentment(2130, "cad", 2850))
        for other in (intent(presentment_details=local("eur", 2850)),
                      intent(presentment_details=local("cad", 2851)),
                      intent(amount=2199, amount_received=2199)):
            with self.assertRaises(Denied):
                reconcile_presentment(row, other)

    def test_renewal_uses_its_own_invoice_not_original_checkout(self):
        renewal = intent(amount=2250, amount_received=2250, presentment_details=local("eur", 2030))
        self.assertEqual(payment_intent_presentment(renewal, expected_total=2250), Presentment(2250, "eur", 2030))
        with self.assertRaises(Denied):
            reconcile_presentment(checkout(), renewal)
