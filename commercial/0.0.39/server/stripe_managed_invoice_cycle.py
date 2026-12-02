"""Verify a current Managed subscription's single, bound invoice item.

Only use after authentication and a durable Checkout binding. This private
USD integration-currency gate does not decide markets or compute taxes. An
unsupported Stripe schema or ambiguous amount refuses rather than issuing.
"""
from dataclasses import dataclass

from .beta import Denied
from .live_webhooks import valid
from .stripe_live_create import PRICE, PRODUCT
from .stripe_lookup import check, one
from .stripe_managed_checkout_request import MODE
from .stripe_money_policy import cents, MAX_EXCLUSIVE_ADDON_MULTIPLE

BASE = 1900
MAX_TIME = 2**63 - 1


@dataclass(frozen=True)
class ManagedCycle:
    invoice: str
    paid_from: int
    paid_through: int
    total_usd_minor: int


def verify_cycle(subscription_row, invoice_row, *, buyer, subscription, first_invoice, now):
    try:
        if (not valid(buyer, r'cus_[A-Za-z0-9]{1,120}')
                or not valid(subscription, r'sub_[A-Za-z0-9]{1,120}')
                or not valid(first_invoice, r'in_[A-Za-z0-9]{1,120}')
                or type(now) is not int or not 0 < now < MAX_TIME):
            raise Denied()
        check(subscription_row, object='subscription', id=subscription, customer=buyer,
              livemode=True, status='active', collection_method='charge_automatically',
              currency='usd', pause_collection=None)
        check(subscription_row['managed_payments'], enabled=True)
        check(subscription_row['metadata'], project='aevrix', price_id=PRICE, billing_mode=MODE)
        invoice = subscription_row['latest_invoice']
        if not valid(invoice, r'in_[A-Za-z0-9]{1,120}'):
            raise Denied()

        item = one(subscription_row['items'])
        item_id = item.get('id')
        if not valid(item_id, r'si_[A-Za-z0-9]{1,120}'):
            raise Denied()
        check(item, object='subscription_item', subscription=subscription, quantity=1)
        price = item['price']
        check(price, object='price', id=PRICE, product=PRODUCT, livemode=True,
              currency='usd', type='recurring', unit_amount=BASE)
        check(price['recurring'], interval='month', interval_count=1, usage_type='licensed')

        begin, end = item['current_period_start'], item['current_period_end']
        if type(begin) is not int or type(end) is not int or not 0 < begin <= now < end <= MAX_TIME:
            raise Denied()
        reason = 'subscription_create' if invoice == first_invoice else 'subscription_cycle'
        check(invoice_row, object='invoice', id=invoice, customer=buyer, livemode=True,
              status='paid', currency='usd', collection_method='charge_automatically',
              billing_reason=reason, subtotal=BASE, total_excluding_tax=BASE,
              amount_shipping=0, amount_overpaid=0, starting_balance=0,
              total_discount_amounts=[])
        if invoice_row.get('total_pretax_credit_amounts', []) != []:
            raise Denied()
        check(invoice_row['parent'], type='subscription_details')
        check(invoice_row['parent']['subscription_details'], subscription=subscription)
        line = one(invoice_row['lines'])
        check(line, object='line_item', invoice=invoice, livemode=True, amount=BASE,
              currency='usd', quantity=1, discount_amounts=[], pretax_credit_amounts=[])
        check(line['parent'], type='subscription_item_details')
        check(line['parent']['subscription_item_details'], subscription=subscription,
              subscription_item=item_id, proration=False)
        check(line['pricing'], type='price_details')
        check(line['pricing']['price_details'], price=PRICE, product=PRODUCT)
        check(line['period'], start=begin, end=end)

        # Separate provider-reported exclusive tax from the exact USD item.
        # No direct Stripe Tax flags, currency guessing or local rates here.
        def breakdown(values):
            if type(values) is not list or len(values) > 12:
                raise Denied()
            result = []
            for row in values:
                check(row, tax_behavior='exclusive')
                result.append(cents(row['amount'], BASE * MAX_EXCLUSIVE_ADDON_MULTIPLE))
            return sorted(result)

        taxes = breakdown(line['taxes'])
        if taxes != breakdown(invoice_row['total_taxes']) or sum(taxes) > BASE * MAX_EXCLUSIVE_ADDON_MULTIPLE:
            raise Denied()
        total = BASE + sum(taxes)
        check(invoice_row, total=total, amount_due=total, amount_paid=total, amount_remaining=0)
        return ManagedCycle(invoice, begin, end, total)
    except Denied:
        raise
    except (KeyError, TypeError, ValueError, IndexError):
        raise Denied() from None
