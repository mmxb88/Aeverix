"""Operator-only Live licence primitives; no public endpoint or Stripe writes."""
import json
import time
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import MAX_LIFETIME, ref
from live_license_guard import LIVE_DOMAIN, _public, verify_live
from .beta import Evidence, Denied, b64
from .stripe_lookup import StripeLookup
from .live_transport import StripeLiveGET


def _public_hex(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw,
                                         serialization.PublicFormat.Raw).hex()


class LiveIssuer:
    """Trusted operator only; not an identity or customer delivery boundary."""

    def __init__(self, *, signing_key, sandbox_public_key_hex, stripe_key, stripe_version,
                 price, product):
        if not isinstance(signing_key, Ed25519PrivateKey):
            raise ValueError('Live signing key required')
        _public(sandbox_public_key_hex)
        self.public = _public_hex(signing_key)
        if self.public == sandbox_public_key_hex:
            raise ValueError('distinct Live signing key required')
        self._key = signing_key
        self._policy = StripeLookup(StripeLiveGET(stripe_key, stripe_version), price, product)
        self.price = price

    def trust(self, customer, subscription):
        if not ref(customer, 'cus_') or not ref(subscription, 'sub_'):
            raise Denied()
        return dict(public_key_hex=self.public, customer_id=customer,
                    subscription_id=subscription, price_id=self.price, live_mode=True)

    def issue(self, customer, subscription):
        return self._issue(customer, subscription, None)

    def issue_for_invoice(self, customer, subscription, invoice):
        """Require the current paid invoice to match an independently selected receipt."""
        if not ref(invoice, 'in_'):
            raise Denied()
        return self._issue(customer, subscription, invoice)

    def check_invoice(self, customer, subscription, invoice):
        """Return fresh evidence and time for an exact invoice without signing."""
        if not ref(invoice, 'in_'):
            raise Denied()
        return self._validated(customer, subscription, invoice)

    def check_current_invoice(self, customer, subscription):
        """Read the active subscription's latest paid invoice from Stripe."""
        return self._validated(customer, subscription, None)

    def _validated(self, customer, subscription, invoice):
        self.trust(customer, subscription)
        e = self._policy._evaluate(customer, subscription, live_mode=True)
        now = int(time.time())
        if (not isinstance(e, Evidence) or (e.customer_id, e.subscription_id, e.price_id) != (customer, subscription, self.price)
                or not ref(e.invoice_id, 'in_') or (invoice is not None and e.invoice_id != invoice)
                or e.live_mode is not True or e.active is not True
                or e.paid is not True or e.complete is not True or e.refunded is not False or e.disputed is not False
                or any(type(t) is not int for t in (now, e.paid_from, e.paid_through, e.observed_at))
                or not (0 < e.paid_from <= now < e.paid_through <= 2**63-1 and 0 <= now-e.observed_at <= 300)):
            raise Denied()
        return e, now

    def _issue(self, customer, subscription, invoice):
        e, now = self._validated(customer, subscription, invoice)
        return self._sign(customer, subscription, e.paid_through, now)

    def _sign(self, customer, subscription, paid_through, now):
        payload = json.dumps(dict(customer_id=customer, subscription_id=subscription,
                                  price_id=self.price, live_mode=True, issued_at=now,
                                  expires_at=min(paid_through, now+MAX_LIFETIME)), separators=(',', ':')).encode()
        return b64(payload) + '.' + b64(self._key.sign(LIVE_DOMAIN + payload))
