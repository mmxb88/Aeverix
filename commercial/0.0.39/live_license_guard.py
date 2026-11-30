"""Offline Live-only client verifier; no server, network or signing dependency."""
import json
import time
from cryptography.exceptions import InvalidSignature
from license_guard import (LicenseError, FIELDS, TRUST_FIELDS, MAX_LIFETIME,
                           decode_segment, ref, unique, read_bounded)

LIVE_DOMAIN = b'aevrix:professional:license:live:v1\x00'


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


def verify_live_files(license_path, config_path):
    try:
        config = json.loads(read_bounded(config_path, 4096), object_pairs_hook=unique)
        token = read_bounded(license_path, 2050).decode('ascii').rstrip('\r\n')
        return verify_live(token, config)
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        raise LicenseError('Live licence verification failed') from None
