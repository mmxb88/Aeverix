"""One-worker OIDC authorization-code flow; no HTTP server or network client.

A trusted HTTP adapter applies the returned Set-Cookie and directs callbacks
here. Only a trusted, fixed configuration exchanges authorization codes.
The returned buyer is not a session; the caller must issue a new session.
"""
import base64
from dataclasses import dataclass
import hashlib
import hmac
import secrets
import threading
import time
from urllib.parse import urlencode

from .beta import Denied
from .live_buyer_identity import _issuer
from .live_webhooks import valid

COOKIE = '__Host-aevrix-login'
TTL = 300
MAX_PENDING = 2048
_TOKEN = r'[A-Za-z0-9_-]{43}'


def _digest(value):
    return hashlib.sha256(value.encode('ascii')).digest()


@dataclass(frozen=True)
class BeginLogin:
    location: str
    set_cookie: str


@dataclass(frozen=True)
class _Pending:
    browser_digest: bytes
    nonce: str
    verifier: str
    expires: float


class LiveOidcFlow:
    """In-memory state lost on restart, never accepted by a second worker."""

    def __init__(self, *, token_verifier, directory, authorize_url, redirect_uri,
                 exchange_code, monotonic=time.monotonic, utc=time.time, form_post=False, pilot_email=False):
        self.verifier, self.directory = token_verifier, directory
        self.form_post = form_post is True
        self._pilot_email = pilot_email is True
        if ((token_verifier.issuer, token_verifier.audience) !=
                (directory.issuer, directory.audience)):
            raise ValueError('OIDC configuration must match the buyer directory')
        self.authorize_url = _issuer(authorize_url)
        self.redirect_uri = _issuer(redirect_uri)
        if not callable(exchange_code):
            raise ValueError('trusted code exchange required')
        self._exchange, self._monotonic, self._utc = exchange_code, monotonic, utc
        self._pending = {}
        self._lock = threading.Lock()

    def begin(self):
        state, browser, nonce, pkce = (secrets.token_urlsafe(32) for _ in range(4))
        challenge = base64.urlsafe_b64encode(_digest(pkce)).decode('ascii').rstrip('=')
        with self._lock:
            now = self._monotonic()
            self._pending = {k: p for k, p in self._pending.items() if p.expires > now}
            key = _digest(state)
            if len(self._pending) >= MAX_PENDING or key in self._pending:
                raise Denied()
            self._pending[key] = _Pending(_digest(browser), nonce, pkce, now+TTL)
        params = dict(response_type='code', scope='openid email' if self._pilot_email else 'openid',
                               client_id=self.verifier.audience,
                               redirect_uri=self.redirect_uri, state=state,
                               nonce=nonce, code_challenge=challenge,
                               code_challenge_method='S256')
        if self.form_post:
            params['response_mode'] = 'form_post'
        query = urlencode(params)
        same_site = 'None' if self.form_post else 'Lax'
        cookie = f'{COOKIE}={browser}; Path=/; Secure; HttpOnly; SameSite={same_site}; Max-Age={TTL}'
        return BeginLogin(self.authorize_url+'?'+query, cookie)

    def finish(self, *, state, browser_cookie, code):
        """Validate and spend state before network exchange; failures need fresh login."""
        if (not valid(state, _TOKEN) or not valid(browser_cookie, _TOKEN)
                or not valid(code, r'[\x21-\x7e]{1,2048}')):
            raise Denied()
        key = _digest(state)
        with self._lock:
            pending = self._pending.get(key)
            if pending is None:
                raise Denied()
            now = self._monotonic()
            if pending.expires <= now:
                del self._pending[key]
                raise Denied()
            if not hmac.compare_digest(pending.browser_digest, _digest(browser_cookie)):
                raise Denied()
            del self._pending[key]
        token = self._exchange(code=code, code_verifier=pending.verifier,
                               client_id=self.verifier.audience,
                               redirect_uri=self.redirect_uri)
        if pending.expires <= self._monotonic():
            raise Denied()
        subject = self.verifier.verify(token, nonce=pending.nonce, now=int(self._utc()))
        return self.directory.resolve(subject)
