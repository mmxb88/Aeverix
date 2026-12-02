"""New, offline candidate for one exact Managed Payments invoice allocation.

Only compare independently retrieved rows from the same verified Stripe
context. Never authorize ownership, license delivery, or a currency conversion.
"""
from dataclasses import dataclass
import re

from .beta import Denied
from .stripe_managed_presentment import payment_intent_presentment
from .stripe_lookup import check, one


@dataclass(frozen=True)
class Capture:
    invoice: str
    total_usd_minor: int


def _id(value, prefix):
    if type(value) is not str or not re.fullmatch(prefix + r"[A-Za-z0-9]{1,120}", value):
        raise Denied()
    return value


def capture(invoice, allocations, intent, charge, *, invoice_id, buyer, subscription, total):
    """Deny ambiguous, split, unallocated, credited, or uncaptured payments."""
    try:
        _id(invoice_id, "in_")
        _id(buyer, "cus_")
        _id(subscription, "sub_")
        if type(total) is not int or not 1900 <= total < 2**31:
            raise Denied()
        check(invoice, object="invoice", id=invoice_id, customer=buyer, livemode=True,
              currency="usd", status="paid", amount_due=total, amount_paid=total,
              amount_remaining=0, total=total, amount_overpaid=0, starting_balance=0,
              post_payment_credit_notes_amount=0, pre_payment_credit_notes_amount=0)
        parent = invoice["parent"]
        check(parent, type="subscription_details")
        check(parent["subscription_details"], subscription=subscription)

        allocation = one(allocations)
        _id(allocation["id"], "inpay_")
        check(allocation, object="invoice_payment", invoice=invoice_id, livemode=True,
              currency="usd", status="paid", amount_paid=total, amount_requested=total)
        payment = allocation["payment"]
        check(payment, type="payment_intent")
        if any(payment.get(name) is not None for name in ("charge", "payment_record")):
            raise Denied()
        pid = _id(payment["payment_intent"], "pi_")

        check(intent, object="payment_intent", id=pid, customer=buyer, livemode=True,
              currency="usd", status="succeeded", amount=total, amount_received=total)
        check(intent["managed_payments"], enabled=True)
        cid = _id(intent["latest_charge"], "ch_")
        check(charge, object="charge", id=cid, payment_intent=pid, customer=buyer,
              livemode=True, currency="usd", status="succeeded", paid=True,
              captured=True, amount=total, amount_captured=total,
              amount_refunded=0, refunded=False, disputed=False)
        # The documented field is disputed; also refuse a non-null dispute
        # reference if a provider representation supplies one.
        if charge.get("dispute") is not None:
            raise Denied()
        payment_intent_presentment(intent, expected_total=total)
        return Capture(invoice_id, total)
    except (KeyError, TypeError, ValueError, IndexError):
        raise Denied() from None
