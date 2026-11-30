"""Verify Stripe-reported amounts; never compute tax or change collection settings."""
from .beta import Denied

MAX_EXCLUSIVE_ADDON_MULTIPLE = 2  # Fail-closed sanity bound, not a rate.


def cents(value, ceiling):
    if type(value) is not int or not 0 <= value <= ceiling:
        raise Denied()
    return value


def _allows_reported_exclusive(price, currency):
    """An unspecified USD price may inherit; transaction math must still prove it.

    Do not calculate a tax, assume a registration, or accept an inclusive price.
    The caller independently pins the trusted provider's exact price/currency;
    positive tax is accepted only with completed calculation and exact amounts.
    """
    mode = price.get('tax_behavior')
    return mode == 'exclusive' or (mode == 'unspecified' and currency == 'usd')


def checkout_total(session, item, base, *, live):
    details = session['total_details']
    tax = cents(details['amount_tax'], base*MAX_EXCLUSIVE_ADDON_MULTIPLE)
    if (type(details['amount_discount']) is not int or details['amount_discount'] != 0
            or type(details['amount_shipping']) is not int or details['amount_shipping'] != 0):
        raise Denied()
    if tax:
        auto = session['automatic_tax']
        if (live is not True or auto['enabled'] is not True or auto['status'] != 'complete'
                or not _allows_reported_exclusive(item['price'],session['currency'])
                or cents(item['amount_tax'],base*MAX_EXCLUSIVE_ADDON_MULTIPLE) != tax
                or cents(item['amount_discount'],0) != 0):
            raise Denied()
    elif ('amount_tax' in item and cents(item['amount_tax'],0) != 0
          or 'amount_discount' in item and cents(item['amount_discount'],0) != 0):
        raise Denied()
    return base+tax


def invoice_total(invoice, line, price, base, *, live):
    taxes=line['taxes']
    if taxes == []:
        # Optional fields were not present in historical Sandbox fixtures.
        if invoice.get('total_taxes',[]) != []:
            raise Denied()
        return base
    if live is not True or not _allows_reported_exclusive(price,invoice['currency']):
        raise Denied()
    auto=invoice['automatic_tax']
    if auto['enabled'] is not True or auto['status'] != 'complete':
        raise Denied()
    for k in ('total_excluding_tax','subtotal_excluding_tax'):
        if cents(invoice[k],base)!=base:
            raise Denied()
    for k in ('total_discount_amounts','total_pretax_credit_amounts'):
        if invoice[k] != []:
            raise Denied()
    for k in ('starting_balance','amount_shipping','amount_overpaid'):
        if cents(invoice[k],0) != 0:
            raise Denied()
    def entries(value):
        if not isinstance(value,list) or not 1<=len(value)<=12:
            raise Denied()
        if any(row['tax_behavior'] != 'exclusive' for row in value):
            raise Denied()
        return sorted(cents(row['amount'],base*MAX_EXCLUSIVE_ADDON_MULTIPLE) for row in value)
    by_line, by_invoice = entries(taxes), entries(invoice['total_taxes'])
    if by_line != by_invoice or not 0 < sum(by_line) <= base*MAX_EXCLUSIVE_ADDON_MULTIPLE:
        raise Denied()
    return base+sum(by_line)
