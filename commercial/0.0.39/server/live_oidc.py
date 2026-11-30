"""Strict server-side ID-token verifier for a single configured OIDC client.

Accept only ID tokens obtained by a trusted authorization-code exchange. The
caller must atomically consume its own browser-bound state and nonce first;
this module does not exchange codes, store sessions or discover providers.
"""
import base64
import binascii
import hmac
import json
from types import MappingProxyType

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from .beta import Denied
from .live_buyer_identity import VerifiedSubject, _issuer
from .live_webhooks import valid


def _bytes(segment):
    if not valid(segment, r'[A-Za-z0-9_-]{1,12288}'):
        raise ValueError()
    decoded = base64.urlsafe_b64decode(segment + '=' * (-len(segment) % 4))
    if base64.urlsafe_b64encode(decoded).decode('ascii').rstrip('=') != segment:
        raise ValueError()
    return decoded


def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError()
        out[key] = value
    return out


def _reject_constant(_):
    raise ValueError()


def _json(segment):
    obj = json.loads(_bytes(segment).decode('utf-8'), object_pairs_hook=_pairs,
                     parse_constant=_reject_constant)
    if type(obj) is not dict:
        raise ValueError()
    return obj


class LiveIdTokenVerifier:
    """Verify RS256 with strictly configured issuer, client and signing keys."""

    def __init__(self, *, issuer, audience, keys, pilot_email=False):
        self.issuer = _issuer(issuer)
        self._pilot_email = pilot_email is True
        if not valid(audience, r'[A-Za-z0-9._-]{3,255}'):
            raise ValueError('invalid OIDC client')
        if type(keys) is not dict or not 1 <= len(keys) <= 8:
            raise ValueError('bounded signing key set required')
        for kid, key in keys.items():
            if (not valid(kid, r'[A-Za-z0-9_.-]{1,128}')
                    or not isinstance(key, rsa.RSAPublicKey)
                    or key.key_size not in (2048, 3072, 4096)
                    or key.public_numbers().e != 65537):
                raise ValueError('unsupported signing key')
        self.audience = audience
        self.keys = MappingProxyType(keys.copy())

    def verify(self, token, *, nonce, now):
        """Return a subject only for a valid fresh token and trusted nonce."""
        try:
            if (type(token) is not str or not 1 <= len(token) <= 16384
                    or not valid(nonce, r'[A-Za-z0-9_-]{32,128}')
                    or type(now) is not int or now <= 0):
                raise ValueError()
            header64, claims64, signature64 = token.split('.')
            header = _json(header64)
            if (set(header) - {'alg', 'kid', 'typ'} or header.get('alg') != 'RS256'
                    or header.get('typ', 'JWT') != 'JWT'
                    or not valid(header.get('kid'), r'[A-Za-z0-9_.-]{1,128}')
                    or header['kid'] not in self.keys):
                raise ValueError()
            key = self.keys[header['kid']]
            signature = _bytes(signature64)
            if len(signature) != key.key_size // 8:
                raise ValueError()
            key.verify(signature, (header64 + '.' + claims64).encode('ascii'),
                       padding.PKCS1v15(), hashes.SHA256())
            claims = _json(claims64)
            azp, aud = claims.get('azp', self.audience), claims.get('aud')
            subject, seen_nonce = claims.get('sub'), claims.get('nonce')
            iat, exp = claims.get('iat'), claims.get('exp')
            nbf = claims.get('nbf', iat)
            if (claims.get('iss') != self.issuer or azp != self.audience
                    or aud not in (self.audience, [self.audience])
                    or not valid(subject, r'[\x21-\x7e]{1,255}')
                    or not valid(seen_nonce, r'[A-Za-z0-9_-]{32,128}')
                    or not hmac.compare_digest(seen_nonce, nonce)
                    or any(type(x) is not int for x in (iat, exp, nbf))
                    or not now - 300 <= iat <= now + 30
                    or not max(now, iat) < exp <= iat + 3600
                    or not iat - 30 <= nbf <= min(now + 30, exp - 1)):
                raise ValueError()
            email = None
            if self._pilot_email:
                email = claims.get('email')
                if (claims.get('email_verified') is not True
                        or not valid(email, r'[A-Za-z0-9.]{1,64}@gmail\.com')):
                    raise ValueError()
                email = email.lower()
            return VerifiedSubject(self.issuer, self.audience, subject, email)
        except (ValueError, TypeError, UnicodeError, OverflowError, RecursionError,
                binascii.Error, InvalidSignature):
            raise Denied() from None
