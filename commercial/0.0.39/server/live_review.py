"""Offline Live entitlement review only. No credentials, network, issuance or deployment."""
from copy import deepcopy

from .beta import Denied
from .stripe_lookup import StripeLookup, ident

FIELDS = frozenset(('subscription', 'invoice', 'payments', 'intent', 'charge'))


def review(snapshot, *, customer, subscription, price, product, observed_at):
    """Review a trusted, contemporaneous five-response snapshot, not a payment proof.

    Only the existing narrow USD 19 untaxed, undiscounted single-card policy is
    evaluated. The caller must not treat a supplied snapshot as a live entitlement.
    The result contains only a review status; no usable Evidence is exported.
    """
    if type(observed_at) is not int or not 0 < observed_at < 2**63:
        raise Denied()
    if type(snapshot) is not dict or set(snapshot) != FIELDS:
        raise Denied()
    try:
        data = deepcopy(snapshot)
        iid = ident(data['invoice']['id'], 'in_')
        pid = ident(data['intent']['id'], 'pi_')
        cid = ident(data['charge']['id'], 'ch_')
        routes = {
            '/v1/subscriptions/'+subscription: ('subscription', {}),
            '/v1/invoices/'+iid: ('invoice', {}),
            '/v1/invoice_payments': ('payments', {'invoice':iid, 'limit':2}),
            '/v1/payment_intents/'+pid: ('intent', {}),
            '/v1/charges/'+cid: ('charge', {}),
        }
    except (KeyError, TypeError, ValueError, RecursionError):
        raise Denied() from None

    def captured_get(path, query, timeout):
        if path not in routes or query != routes[path][1]:
            raise Denied()
        return data[routes[path][0]]

    policy = StripeLookup(captured_get, price, product, clock=lambda: observed_at)
    policy._evaluate(customer, subscription, live_mode=True)
    return 'live_snapshot_review_passed'
