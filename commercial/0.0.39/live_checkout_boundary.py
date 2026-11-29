"""Strict live Checkout product boundary, independent of secrets and network.

Call only after the webhook signature is verified and the session and complete
line-item page were re-read using the pinned merchant's API credentials.
The booleans and account context must come from trusted server infrastructure,
never from a request body. This module does not issue licences.
"""
from dataclasses import dataclass
import re

from license_guard import ref
from server.stripe_lookup import check, one
from server.beta import Denied


@dataclass(frozen=True)
class Purchase:
    event: str
    session: str
    customer: str
    subscription: str


def route_purchase(event, session, lines, *, signature_verified, api_account,
                   expected_account, price, product, customer, subscription):
    if (signature_verified is not True or not ref(expected_account, 'acct_')
            or api_account != expected_account
            or not ref(price, 'price_') or not ref(product, 'prod_')
            or not ref(customer, 'cus_') or not ref(subscription, 'sub_')):
        raise Denied()
    try:
        sid = session['id']
        if not isinstance(sid, str) or not re.fullmatch(r'cs_live_[A-Za-z0-9]{1,120}', sid):
            raise Denied()
        check(event, object='event', type='checkout.session.completed', livemode=True)
        if not ref(event['id'], 'evt_'):
            raise Denied()
        if 'account' in event:
            check(event, account=expected_account)
        check(event['data']['object'], object='checkout.session', id=sid)
        # The webhook announces an event; the pinned merchant readback is the
        # authority for payment status and price, never metadata or a redirect.
        check(session, object='checkout.session', livemode=True, mode='subscription',
              status='complete', payment_status='paid', currency='usd',
              customer=customer, subscription=subscription, amount_subtotal=1900)
        item = one(lines)
        check(item, object='item', quantity=1, currency='usd', amount_subtotal=1900,
              amount_discount=0)
        check(item['price'], object='price', id=price, product=product, livemode=True,
              type='recurring', currency='usd', unit_amount=1900)
        check(item['price']['recurring'], interval='month', interval_count=1,
              usage_type='licensed')
        return Purchase(event['id'], sid, customer, subscription)
    except (KeyError, TypeError, IndexError):
        raise Denied() from None
