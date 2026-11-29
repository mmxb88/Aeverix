"""Offline beta license verification, compatible with Aevrix Go billing v1."""
import base64
import binascii
import json
import re
import time
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DOMAIN = b'aevrix:professional:license:v1\x00'
MAX_LIFETIME = 86400
FIELDS = ('customer_id', 'subscription_id', 'price_id', 'live_mode', 'issued_at', 'expires_at')
TRUST_FIELDS = ('public_key_hex', 'customer_id', 'subscription_id', 'price_id', 'live_mode')


class LicenseError(ValueError):
    pass


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise LicenseError('duplicate field')
        result[k] = v
    return result


def read_bounded(path, limit):
    with Path(path).open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise LicenseError('file too large')
    return data


def ref(value, prefix):
    return isinstance(value, str) and len(value) <= 128 and re.fullmatch(re.escape(prefix) + r'[A-Za-z0-9_]+', value) is not None


def validate_trust(config):
    if not isinstance(config, dict) or set(config) != set(TRUST_FIELDS):
        raise LicenseError('invalid trust configuration')
    if config['live_mode'] is not False:
        raise LicenseError('sandbox only')
    if not all(ref(config[k], p) for k, p in [('customer_id', 'cus_'), ('subscription_id', 'sub_'), ('price_id', 'price_')]):
        raise LicenseError('invalid configured identity')
    k = config['public_key_hex']
    if not isinstance(k, str) or re.fullmatch(r'[0-9a-fA-F]{64}', k) is None:
        raise LicenseError('invalid public key')
    return Ed25519PublicKey.from_public_bytes(bytes.fromhex(k))


def decode_segment(value):
    if not value or re.fullmatch(r'[A-Za-z0-9_-]+', value) is None:
        raise LicenseError('invalid encoding')
    try:
        raw = base64.b64decode(value + '=' * (-len(value) % 4), altchars=b'-_', validate=True)
    except (ValueError, binascii.Error):
        raise LicenseError('invalid encoding') from None
    if base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii') != value:
        raise LicenseError('noncanonical encoding')
    return raw


def verify(token, config, now=None):
    """Verify with independently provisioned local trust. Not a DRM boundary."""
    try:
        key = validate_trust(config)
        if not isinstance(token, str) or len(token) > 2048 or token.count('.') != 1:
            raise LicenseError('invalid token')
        payload, signature = map(decode_segment, token.split('.'))
        if len(signature) != 64:
            raise LicenseError('invalid signature')
        key.verify(signature, DOMAIN + payload)
        claims = json.loads(payload.decode('utf-8'), object_pairs_hook=unique)
        if not isinstance(claims, dict) or tuple(claims) != FIELDS:
            raise LicenseError('invalid claims')
        if json.dumps(claims, ensure_ascii=False, separators=(',', ':')).encode('utf-8') != payload:
            raise LicenseError('noncanonical claims')
        for name in ('customer_id', 'subscription_id', 'price_id'):
            if claims[name] != config[name]:
                raise LicenseError('identity mismatch')
        if claims['live_mode'] is not False:
            raise LicenseError('sandbox only')
        now = int(time.time()) if now is None else now
        issued, expires = claims['issued_at'], claims['expires_at']
        if any(type(t) is not int for t in (now, issued, expires)) or not (0 < issued <= now < expires <= 2**63-1 and expires - issued <= MAX_LIFETIME):
            raise LicenseError('invalid license lifetime')
        return claims
    except (ValueError, TypeError, UnicodeError, InvalidSignature, OverflowError, RecursionError):
        raise LicenseError('license verification failed') from None


def verify_files(license_path, config_path):
    try:
        config = json.loads(read_bounded(config_path, 4096), object_pairs_hook=unique)
        token = read_bounded(license_path, 2050).decode('ascii').rstrip('\r\n')
        return verify(token, config)
    except (OSError, ValueError, TypeError, UnicodeError, RecursionError):
        raise LicenseError('license verification failed') from None
