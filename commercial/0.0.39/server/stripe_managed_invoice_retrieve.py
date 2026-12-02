"""Read only the payment proof for a buyer's already-bound Managed invoice."""
import time
from urllib.parse import urlencode

from .beta import Denied, Evidence
from .live_webhooks import valid
from .stripe_checkout import StripeLiveCheckoutRead
from .stripe_live_create import PRICE, PRODUCT
from .stripe_lookup import one, check
from .stripe_managed_checkout_retrieve import TASKORA_LIVE
from .stripe_managed_invoice_allocation import capture
from .stripe_managed_invoice_cycle import verify_cycle


class StripeManagedInvoiceRetrieve:
    def __init__(self, *, key):
        self.__reader = StripeLiveCheckoutRead(key=key, price=PRICE, product=PRODUCT)

    def capture_bound(self, *, invoice_id, buyer, subscription, total):
        # Internal caller only: no request parameters, independent full
        # line/price/cycle verification first, signed notification required.
        if (not valid(invoice_id, r'in_[A-Za-z0-9]{1,120}')
                or not valid(buyer, r'cus_[A-Za-z0-9]{1,120}')
                or not valid(subscription, r'sub_[A-Za-z0-9]{1,120}')
                or type(total) is not int or not 1900 <= total < 2**31):
            raise Denied()

        def read(path):
            return self.__reader._perform(path, form=None, idempotency=None)

        check(read('/v1/account'), object='account', id=TASKORA_LIVE)
        invoice = read('/v1/invoices/' + invoice_id)
        return self._capture(read, invoice, invoice_id=invoice_id, buyer=buyer, subscription=subscription, total=total)

    @staticmethod
    def _capture(read, invoice, *, invoice_id, buyer, subscription, total):
        check(invoice, object='invoice', id=invoice_id, customer=buyer, status='paid',
              livemode=True, currency='usd', amount_paid=total)
        parent = invoice.get('parent')
        check(parent, type='subscription_details')
        check(parent.get('subscription_details'), subscription=subscription)
        allocations = read('/v1/invoice_payments?' + urlencode({'invoice': invoice_id, 'limit': 2}))
        payment = one(allocations)
        check(payment, object='invoice_payment', invoice=invoice_id, livemode=True,
              currency='usd', status='paid', amount_paid=total)
        typed = payment.get('payment')
        check(typed, type='payment_intent')
        pid = typed.get('payment_intent')
        if not valid(pid, r'pi_[A-Za-z0-9]{1,120}'):
            raise Denied()
        intent = read('/v1/payment_intents/' + pid)
        check(intent, object='payment_intent', id=pid, customer=buyer, livemode=True,
              status='succeeded', currency='usd')
        check(intent.get('managed_payments'), enabled=True)
        cid = intent.get('latest_charge')
        if not valid(cid, r'ch_[A-Za-z0-9]{1,120}'):
            raise Denied()
        return capture(invoice, allocations, intent, read('/v1/charges/' + cid),
                       invoice_id=invoice_id, buyer=buyer, subscription=subscription, total=total)

    def verify_paid_cycle(self, *, buyer, subscription, first_invoice, receipt_invoice,
                          expected_initial_total=None):
        """Combine current cycle and exact capture into evidence; not a public API.

        A trusted caller must independently authenticate the durable buyer and
        saved initial Checkout invoice, and admit only a signed inbox receipt
        for receipt_invoice. All Stripe reads here share the same credential.
        """
        if (not valid(receipt_invoice, r'in_[A-Za-z0-9]{1,120}')
                or (expected_initial_total is not None and first_invoice != receipt_invoice)):
            raise Denied()
        return self._verify_cycle(
            buyer=buyer, subscription=subscription, first_invoice=first_invoice,
            require_receipt=lambda invoice: invoice == receipt_invoice,
            expected_initial_total=expected_initial_total,
        )

    def _verify_cycle(self, *, buyer, subscription, first_invoice, require_receipt, expected_initial_total=None):
        """Trusted gate only: latest invoice from Stripe, never the browser."""
        if any(not valid(value, prefix + r'[A-Za-z0-9]{1,120}')
               for value, prefix in ((buyer, 'cus_'), (subscription, 'sub_'),
                                     (first_invoice, 'in_'))):
            raise Denied()
        if (expected_initial_total is not None
                and (type(expected_initial_total) is not int or expected_initial_total < 1900)):
            raise Denied()
        started = time.monotonic()
        observed = int(time.time())

        def read(path):
            if time.monotonic() - started >= 8:
                raise Denied()
            obj = self.__reader._perform(path, form=None, idempotency=None)
            if time.monotonic() - started >= 8:
                raise Denied()
            return obj

        check(read('/v1/account'), object='account', id=TASKORA_LIVE)
        sub = read('/v1/subscriptions/' + subscription)
        check(sub, object='subscription', id=subscription, customer=buyer, livemode=True)
        receipt_invoice = sub.get('latest_invoice')
        if (not valid(receipt_invoice, r'in_[A-Za-z0-9]{1,120}')
                or require_receipt(receipt_invoice) is not True):
            raise Denied()
        invoice = read('/v1/invoices/' + receipt_invoice)
        cycle = verify_cycle(sub, invoice, buyer=buyer, subscription=subscription,
                             first_invoice=first_invoice, now=observed)
        if expected_initial_total is not None and cycle.total_usd_minor != expected_initial_total:
            raise Denied()
        self._capture(read, invoice, invoice_id=cycle.invoice, buyer=buyer,
                      subscription=subscription, total=cycle.total_usd_minor)
        if not 0 <= int(time.time()) - observed <= 8 or int(time.time()) >= cycle.paid_through:
            raise Denied()
        return Evidence(buyer, subscription, cycle.invoice, PRICE, True, True, True,
                        True, False, False, cycle.paid_from, cycle.paid_through, observed)
