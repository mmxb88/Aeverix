"""Offline composition of the existing buyer binding, inbox and Managed reads.

Requires an already-established *durable* initial Checkout link. It neither
creates that link nor issues licences. This module has no public HTTP route.
"""
from contextlib import closing
import sqlite3

from .beta import Denied, Evidence
from .checkout_binding import CheckoutBinding
from .live_webhooks import LiveInbox, valid
from .stripe_checkout import CheckoutUnavailable
from .stripe_live_create import PRICE, PRODUCT
from .stripe_managed_invoice_retrieve import StripeManagedInvoiceRetrieve


class ManagedPaidGate:
    def __init__(self, *, binding, inbox, retrieve):
        if (type(binding) is not CheckoutBinding or binding.policy != (PRICE, PRODUCT)
                or type(inbox) is not LiveInbox or inbox.price != PRICE
                or type(retrieve) is not StripeManagedInvoiceRetrieve
                or binding.path == inbox.path):
            raise ValueError("separate Live stores with the exact Managed offer required")
        self._binding, self._inbox, self._retrieve = binding, inbox, retrieve

    def _bound(self, expected=None):
        binding = self._binding
        buyer = binding._buyer()
        if expected is not None and buyer != expected:
            raise Denied()
        with binding._tx() as db:
            row = binding._row(db, buyer)
            if (row is None or not binding._valid_session(row[4])
                    or not valid(row[5], r"sub_[A-Za-z0-9]{1,120}")
                    or not valid(row[6], r"in_[A-Za-z0-9]{1,120}")):
                raise Denied()
            if binding._buyer() != buyer:
                raise Denied()
        return buyer, row

    def _receipt(self, invoice):
        with closing(self._inbox._connect()) as db:
            self._inbox._schema(db)
            found = db.execute("SELECT event_id, received FROM receipts WHERE kind=? AND object_id=?",
                               ("invoice.paid", invoice)).fetchone()
        if (found is None or not valid(found[0], r"evt_[A-Za-z0-9]{1,120}")
                or type(found[1]) is not int or found[1] <= 0):
            raise Denied()
        return found

    def _validate(self, evidence, buyer, bound, invoice, receipt):
        if (type(evidence) is not Evidence
                or (evidence.customer_id, evidence.subscription_id, evidence.invoice_id,
                    evidence.price_id) != (buyer.customer, bound[5], invoice, PRICE)
                or not all(v is True for v in (evidence.live_mode, evidence.active,
                                               evidence.paid, evidence.complete))
                or evidence.refunded is not False or evidence.disputed is not False):
            raise Denied()
        if self._bound(buyer) != (buyer, bound) or self._receipt(invoice) != receipt:
            raise Denied()
        return evidence

    def prove_latest(self):
        """Resolve provider-selected current invoice, then require signed receipt."""
        try:
            buyer, bound = self._bound()
            receipts = {}
            def require_receipt(invoice):
                receipts[invoice] = self._receipt(invoice)
                return True

            evidence = self._retrieve._verify_cycle(buyer=buyer.customer,
                     subscription=bound[5], first_invoice=bound[6], require_receipt=require_receipt)
            if type(evidence) is not Evidence or evidence.invoice_id not in receipts:
                raise Denied()
            return self._validate(evidence, buyer, bound, evidence.invoice_id, receipts[evidence.invoice_id])
        except (sqlite3.Error, OSError, ValueError, CheckoutUnavailable):
            raise Denied() from None

    def prove_current(self, receipt_invoice):
        """Trust the invoice reference only as a hint; return no grant on failure."""
        if not valid(receipt_invoice, r"in_[A-Za-z0-9]{1,120}"):
            raise Denied()
        try:
            buyer, bound = self._bound()
            receipt = self._receipt(receipt_invoice)
            evidence = self._retrieve.verify_paid_cycle(buyer=buyer.customer,
                            subscription=bound[5], first_invoice=bound[6],
                            receipt_invoice=receipt_invoice)
            return self._validate(evidence, buyer, bound, receipt_invoice, receipt)
        except (sqlite3.Error, OSError, ValueError, CheckoutUnavailable):
            raise Denied() from None
