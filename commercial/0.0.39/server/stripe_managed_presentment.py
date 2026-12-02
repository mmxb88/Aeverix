"""Validate USD integration amounts and separate Stripe Adaptive Pricing data.

Inputs must be authenticated snapshots of the exact Stripe objects already
bound by the caller to Taskora Live and to the buyer's Checkout/invoice. This
module does not authorize a market, verify ownership, reconcile FX, or prove
payment independently. The original price is 1900 USD cents; totals may
include Stripe-managed tax. Local amounts are never substituted for USD.
"""
from dataclasses import dataclass
import re

from .beta import Denied

LIST_USD_MINOR = 1900
_LIMIT = 2**31


@dataclass(frozen=True)
class Presentment:
    total_usd_minor: int | None
    presentment_currency: str | None
    presentment_amount_minor: int | None


def _require_managed(row, kind):
    if (type(row) is not dict or row.get("object") != kind
            or row.get("livemode") is not True or row.get("currency") != "usd"):
        raise Denied()
    managed = row.get("managed_payments")
    if type(managed) is not dict or managed.get("enabled") is not True:
        raise Denied()


def _total(amount, expected):
    if type(amount) is not int or not LIST_USD_MINOR <= amount < _LIMIT:
        raise Denied()
    if expected is not None and (type(expected) is not int or expected != amount):
        raise Denied()
    return amount


def _details(row, amount):
    details = row.get("presentment_details")
    if details is None:
        return Presentment(amount, None, None)
    if type(details) is not dict:
        raise Denied()
    currency = details.get("presentment_currency")
    local = details.get("presentment_amount")
    if (amount is None or type(currency) is not str or not re.fullmatch(r"[a-z]{3}", currency)
            or type(local) is not int or not 0 < local < _LIMIT
            or (currency == "usd" and local != amount)):
        raise Denied()
    return Presentment(amount, currency, local)


def checkout_presentment(session, *, expected_total=None):
    """Validate the distinct USD list subtotal and tax-inclusive total.

    With no total yet, a Stripe open/unpaid handoff may report None. An open
    session is never payment evidence. Compare a completed paid total with the
    signed invoice's independently verified USD amount in the caller.
    """
    _require_managed(session, "checkout.session")
    if (session.get("mode") != "subscription"
            or type(session.get("amount_subtotal")) is not int
            or session["amount_subtotal"] != LIST_USD_MINOR):
        raise Denied()
    state = session.get("status"), session.get("payment_status")
    if state not in (("open", "unpaid"), ("complete", "paid")):
        raise Denied()
    amount = session.get("amount_total")
    if amount is None and state == ("open", "unpaid") and expected_total is None:
        return _details(session, None)
    return _details(session, _total(amount, expected_total))


def payment_intent_presentment(intent, *, expected_total=None):
    """Inspect a succeeded USD intent; independently require charge capture."""
    _require_managed(intent, "payment_intent")
    if intent.get("status") != "succeeded":
        raise Denied()
    amount = _total(intent.get("amount"), expected_total)
    if type(intent.get("amount_received")) is not int or intent["amount_received"] != amount:
        raise Denied()
    return _details(intent, amount)


def reconcile_presentment(checkout, intent):
    """Compare snapshots only for an already-proven original payment pair.

    Stripe can omit optional presentment data. If both supplied localized
    amounts, they must agree. For renewal use PaymentIntent alone against the
    new invoice's USD total, not the original Checkout or invoice data.
    """
    if (type(checkout) is not dict or
            (checkout.get("status"), checkout.get("payment_status")) != ("complete", "paid")):
        raise Denied()
    left = checkout_presentment(checkout)
    right = payment_intent_presentment(intent, expected_total=left.total_usd_minor)
    if left.presentment_currency is not None and right.presentment_currency is not None and left != right:
        raise Denied()
    return right if right.presentment_currency is not None else left
