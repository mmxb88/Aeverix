"""Parse an operator-trusted provider's bounded public RSA key snapshot.

Never use a URL or key-set supplied by a login request or token. This parser
does not confer provenance and does not fetch or refresh keys.
"""
import json

from cryptography.hazmat.primitives.asymmetric import rsa

from .live_oidc import _bytes, _pairs, _reject_constant
from .live_webhooks import valid

MAX_BYTES = 16384


def _uint(encoded):
    raw = _bytes(encoded)
    if not raw or raw[0] == 0:
        raise ValueError()
    return int.from_bytes(raw, 'big')


def decode_rs256_keys(snapshot):
    try:
        if type(snapshot) is not bytes or not 1 <= len(snapshot) <= MAX_BYTES:
            raise ValueError()
        data = json.loads(snapshot.decode('utf-8'), object_pairs_hook=_pairs,
                          parse_constant=_reject_constant)
        if type(data) is not dict or set(data) != {'keys'}:
            raise ValueError()
        rows = data['keys']
        if type(rows) is not list or not 1 <= len(rows) <= 8:
            raise ValueError()
        result = {}
        for row in rows:
            if (type(row) is not dict or set(row) != {'kty','use','alg','kid','n','e'}
                    or row['kty'] != 'RSA' or row['use'] != 'sig' or row['alg'] != 'RS256'
                    or not valid(row['kid'], r'[A-Za-z0-9_.-]{1,128}')
                    or row['kid'] in result or not valid(row['n'], r'[A-Za-z0-9_-]{342,683}')
                    or row['e'] != 'AQAB'):
                raise ValueError()
            n = _uint(row['n'])
            if n.bit_length() not in (2048, 3072, 4096) or not n % 2:
                raise ValueError()
            result[row['kid']] = rsa.RSAPublicNumbers(65537,n).public_key()
        return result
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise ValueError('invalid trusted RSA signing-key snapshot') from None
