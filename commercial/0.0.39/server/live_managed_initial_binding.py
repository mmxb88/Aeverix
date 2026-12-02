"""New inactive Managed initial binder. No public route, signing or issuance."""
from contextlib import closing
import sqlite3

from .beta import Denied, Evidence
from .stripe_managed_presentment import checkout_presentment
from .checkout_binding import CheckoutBinding
from .live_webhooks import LiveInbox, valid
from .stripe_checkout import CheckoutUnavailable, PATH, StripeLiveCheckoutRead
from .stripe_live_create import PRICE, PRODUCT
from .stripe_lookup import check, one
from .stripe_managed_checkout_request import MODE
from .stripe_managed_checkout_retrieve import TASKORA_LIVE
from .stripe_managed_invoice_retrieve import StripeManagedInvoiceRetrieve


class ManagedInitialBinder:
    def __init__(self, *, key, binding, inbox, admit, enabled=False):
        if (enabled is not True or type(binding) is not CheckoutBinding
                or binding.policy != (PRICE, PRODUCT) or type(inbox) is not LiveInbox
                or inbox.price != PRICE or binding.path == inbox.path or not callable(admit)):
            raise ValueError("explicit separate Managed binding policy required")
        self._binding, self._inbox, self._admit = binding, inbox, admit
        self.__checkout = StripeLiveCheckoutRead(key=key, price=PRICE, product=PRODUCT)
        self.__invoice = StripeManagedInvoiceRetrieve(key=key)

    def _receipt(self, invoice):
        with closing(self._inbox._connect()) as db:
            self._inbox._schema(db)
            row = db.execute("SELECT event_id, received FROM receipts WHERE kind=? AND object_id=?",
                             ("invoice.paid", invoice)).fetchone()
        if (row is None or not valid(row[0], r"evt_[A-Za-z0-9]{1,120}")
                or type(row[1]) is not int or not 0 < row[1] <= self._binding._now()):
            raise Denied()
        return row

    def _snapshot(self, buyer, db):
        if self._binding._buyer() != buyer or self._admit(buyer) is not True:
            raise Denied()
        row = self._binding._row(db, buyer)
        if row is None:
            raise Denied()
        customer, nonce, created, expires, session, old_sub, old_invoice = row
        if (not valid(nonce, r"[0-9a-f]{64}") or not self._binding._valid_session(session)
                or type(created) is not int or type(expires) is not int
                or not 0 < created <= self._binding._now() or not created < expires
                or (old_sub is None) != (old_invoice is None)):
            raise Denied()
        return row

    def link_initial(self):
        binding = self._binding
        try:
            buyer = binding._buyer()
            with binding._tx() as db:
                saved = self._snapshot(buyer, db)
            customer, nonce, _, expires, session, old_sub, old_invoice = saved

            def read(path):
                return self.__checkout._perform(path, form=None, idempotency=None)

            check(read("/v1/account"), object="account", id=TASKORA_LIVE)
            checkout = read(PATH + "/" + session + "?expand%5B%5D=line_items")
            check(checkout, object="checkout.session", id=session, livemode=True, mode="subscription",
                  status="complete", payment_status="paid", payment_link=None, currency="usd",
                  client_reference_id=nonce, customer=customer, expires_at=expires, amount_subtotal=1900)
            check(checkout["managed_payments"], enabled=True)
            check(checkout["metadata"], project="aevrix", price_id=PRICE, billing_mode=MODE)
            invoice, sub, total = checkout["invoice"], checkout["subscription"], checkout["amount_total"]
            if (not valid(invoice, r"in_[A-Za-z0-9]{1,120}")
                    or not valid(sub, r"sub_[A-Za-z0-9]{1,120}")
                    or type(total) is not int or not 1900 <= total < 2**31
                    or (old_sub is not None and (old_sub, old_invoice) != (sub, invoice))):
                raise Denied()
            checkout_presentment(checkout, expected_total=total)
            line = one(checkout["line_items"])
            check(line, object="item", quantity=1, currency="usd", amount_subtotal=1900,
                  amount_total=total, amount_discount=0, amount_tax=total-1900)
            check(checkout["total_details"], amount_discount=0, amount_shipping=0, amount_tax=total-1900)
            check(line["price"], object="price", id=PRICE, product=PRODUCT, livemode=True,
                  type="recurring", unit_amount=1900, currency="usd")
            check(line["price"]["recurring"], interval="month", interval_count=1, usage_type="licensed")

            receipt = self._receipt(invoice)
            evidence = self.__invoice.verify_paid_cycle(buyer=customer, subscription=sub,
                            first_invoice=invoice, receipt_invoice=invoice, expected_initial_total=total)
            if (type(evidence) is not Evidence
                    or (evidence.customer_id,evidence.subscription_id,evidence.invoice_id,evidence.price_id)
                    != (customer,sub,invoice,PRICE)
                    or not all(x is True for x in (evidence.paid,evidence.active,evidence.complete,evidence.live_mode))
                    or evidence.refunded is not False or evidence.disputed is not False):
                raise Denied()
            with binding._tx() as db:
                now = binding._now()
                if (self._snapshot(buyer, db) != saved or self._receipt(invoice) != receipt
                        or not 0 <= now - evidence.observed_at <= 8
                        or not evidence.paid_from <= now < evidence.paid_through):
                    raise Denied()
                if old_sub is None:
                    if db.execute("UPDATE bindings SET subscription=?,invoice=? WHERE principal=? "
                                  "AND subscription IS NULL AND invoice IS NULL",
                                  (sub, invoice, buyer.principal)).rowcount != 1:
                        raise Denied()
            return evidence
        except (KeyError, IndexError, TypeError, ValueError, OSError, sqlite3.Error, CheckoutUnavailable):
            raise Denied() from None
