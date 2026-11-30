"""Operator-only Live licence primitives; no public endpoint or Stripe writes."""
import json
import time
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import (LicenseError, FIELDS, TRUST_FIELDS, MAX_LIFETIME,
                           decode_segment, ref, unique)
from .beta import Evidence, Denied, b64
from .stripe_lookup import StripeLookup
from .live_transport import StripeLiveGET

LIVE_DOMAIN = b'aevrix:professional:license:live:v1\x00'


def _public_hex(key):
    return key.public_key().public_bytes(serialization.Encoding.Raw,
                                         serialization.PublicFormat.Raw).hex()


def _public(value):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if type(value) is not str or len(value) != 64 or any(c not in '0123456789abcdef' for c in value):
        raise LicenseError('invalid public key')
    return Ed25519PublicKey.from_public_bytes(bytes.fromhex(value))


def verify_live(token, config, now=None):
    """Use independently provisioned Live trust only; no Sandbox fallback."""
    try:
        if type(config) is not dict or set(config) != set(TRUST_FIELDS) or config['live_mode'] is not True:
            raise LicenseError('Live trust required')
        for name, prefix in (('customer_id', 'cus_'), ('subscription_id', 'sub_'), ('price_id', 'price_')):
            if not ref(config[name], prefix):
                raise LicenseError('invalid identity')
        key = _public(config['public_key_hex'])
        if type(token) is not str or len(token) > 2048 or token.count('.') != 1:
            raise LicenseError('invalid token')
        payload, signature = map(decode_segment, token.split('.'))
        if len(signature) != 64:
            raise LicenseError('invalid signature')
        key.verify(signature, LIVE_DOMAIN + payload)
        claims = json.loads(payload.decode('utf-8'), object_pairs_hook=unique)
        if type(claims) is not dict or tuple(claims) != FIELDS:
            raise LicenseError('invalid claims')
        if json.dumps(claims, ensure_ascii=False, separators=(',', ':')).encode('utf-8') != payload:
            raise LicenseError('noncanonical claims')
        if claims['live_mode'] is not True or any(claims[n] != config[n] for n in ('customer_id', 'subscription_id', 'price_id')):
            raise LicenseError('identity or mode mismatch')
        now = int(time.time()) if now is None else now
        issued, expires = claims['issued_at'], claims['expires_at']
        if any(type(t) is not int for t in (now, issued, expires)) or not (0 < issued <= now < expires <= 2**63-1 and expires - issued <= MAX_LIFETIME):
            raise LicenseError('invalid lifetime')
        return claims
    except (ValueError, TypeError, UnicodeError, InvalidSignature, OverflowError, RecursionError):
        raise LicenseError('Live licence verification failed') from None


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

    def _issue(self, customer, subscription, invoice):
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
        payload = json.dumps(dict(customer_id=customer, subscription_id=subscription,
                                  price_id=self.price, live_mode=True, issued_at=now,
                                  expires_at=min(e.paid_through, now+MAX_LIFETIME)), separators=(',', ':')).encode()
        return b64(payload) + '.' + b64(self._key.sign(LIVE_DOMAIN + payload))
