"""Opt-in live licence claim format. No network, listener, or payment operations."""
import json
import time
from cryptography.exceptions import InvalidSignature
from license_guard import (
    FIELDS, MAX_LIFETIME, TRUST_FIELDS, LicenseError, decode_segment, ref,
    unique,
)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

LIVE_DOMAIN = b'aevrix:professional:license:live:v1\x00'

def verify_live(token, trust, now=None):
    """Require independently provisioned live trust and a live-domain signature."""
    try:
        if not isinstance(trust, dict) or set(trust) != set(TRUST_FIELDS) or trust['live_mode'] is not True:
            raise LicenseError('invalid live trust')
        public = trust['public_key_hex']
        if not isinstance(public, str) or len(public) != 64 or any(c not in '0123456789abcdef' for c in public):
            raise LicenseError('invalid public key')
        if not all(ref(trust[field], prefix) for field, prefix in (
            ('customer_id', 'cus_'), ('subscription_id', 'sub_'), ('price_id', 'price_'),
        )):
            raise LicenseError('invalid live identity')
        if not isinstance(token, str) or len(token) > 2048 or token.count('.') != 1:
            raise LicenseError('invalid token')
        payload, signature = map(decode_segment, token.split('.'))
        if len(signature) != 64:
            raise LicenseError('invalid signature')
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public)).verify(signature, LIVE_DOMAIN + payload)
        claims = json.loads(payload.decode('utf-8'), object_pairs_hook=unique)
        if not isinstance(claims, dict) or tuple(claims) != FIELDS:
            raise LicenseError('invalid claims')
        if json.dumps(claims, ensure_ascii=False, separators=(',', ':')).encode() != payload:
            raise LicenseError('noncanonical claims')
        if claims['live_mode'] is not True or any(claims[name] != trust[name] for name in FIELDS[:3]):
            raise LicenseError('invalid live entitlement')
        now = int(time.time()) if now is None else now
        issued, expires = claims['issued_at'], claims['expires_at']
        if any(type(t) is not int for t in (issued, now, expires)) or not (
            0 < issued <= now < expires <= 2**63-1 and expires-issued <= MAX_LIFETIME
        ):
            raise LicenseError('invalid live licence lifetime')
        return claims
    except (ValueError, TypeError, UnicodeError, InvalidSignature, OverflowError, RecursionError):
        raise LicenseError('live licence verification failed') from None
