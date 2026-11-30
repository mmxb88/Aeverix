"""Google identity-only pilot. No checkout, Stripe calls, or account enrolment."""
import hashlib
import hmac
import http.client
import os
import ssl
import threading
import time

from .beta import Denied
from .checkout_binding import AuthenticatedBuyer
from .live_oidc import LiveIdTokenVerifier, _json
from .live_oidc_exchange import OidcCodeExchange
from .live_oidc_flow import LiveOidcFlow
from .live_oidc_http import BuyerSessions, RETURN, SignInHttp
from .live_oidc_jwks import MAX_BYTES, decode_rs256_keys
from .live_webhooks import valid

ISSUER = 'https://accounts.google.com'
AUTHORIZE = ISSUER + '/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'
KEY_HOST = 'www.googleapis.com'
KEY_PATH = '/oauth2/v3/certs'
EDGE = 'https://aevrix-webhook-sandbox-preflight.onrender.com'
PRIVATE_ID = 'srv-dc69lbh5efls73avjf50'
AUDIENCE = 'AEVRIX_SANDBOX_OIDC_CLIENT_ID'
SECRET = 'AEVRIX_SANDBOX_OIDC_CLIENT_SECRET'
ENABLE = 'AEVRIX_SANDBOX_OIDC_ENABLE'
IDENTITY_ONLY = 'cus_AevrixSandboxIdentityOnly'


def fetch_google_keys():
    tls = ssl.create_default_context()
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    conn = http.client.HTTPSConnection(KEY_HOST, timeout=3, context=tls)
    try:
        conn.request('GET', KEY_PATH, headers={
            'Accept':'application/json', 'Accept-Encoding':'identity', 'Connection':'close'})
        r = conn.getresponse()
        if (r.status != 200 or r.headers.get_all('Location')
                or r.headers.get_all('Content-Encoding',[]) not in ([], ['identity'])
                or len(r.headers.get_all('Content-Type',[])) != 1
                or r.headers.get_content_type() != 'application/json'):
            raise ValueError('unexpected key response')
        raw = r.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:
            raise ValueError('overlong key response')
        return raw
    finally:
        conn.close()


class GoogleKeyVerifier:
    issuer = ISSUER

    def __init__(self, audience, *, fetch=fetch_google_keys, clock=time.monotonic, pilot_email=False):
        self.audience, self._fetch, self._clock = audience, fetch, clock
        self._pilot_email = pilot_email is True
        self._lock = threading.Lock()
        self._verified = None
        self._usable_until = self._next_attempt = 0

    def verify(self, token, *, nonce, now):
        try:
            if type(token) is not str or not 1 <= len(token) <= 16384:
                raise ValueError()
            header, _, _ = token.split('.')
            parsed = _json(header)
            kid = parsed.get('kid')
            if (set(parsed)-{'alg','kid','typ'} or parsed.get('alg')!='RS256'
                    or parsed.get('typ','JWT')!='JWT' or not valid(kid,r'[A-Za-z0-9_.-]{1,128}')):
                raise ValueError()
            with self._lock:
                current = self._clock()
                candidate = self._verified
                if (candidate is None or current >= self._usable_until or kid not in candidate.keys):
                    if current >= self._next_attempt:
                        self._next_attempt = current + 20
                        try:
                            keys = decode_rs256_keys(self._fetch())
                            candidate = LiveIdTokenVerifier(issuer=self.issuer,audience=self.audience,keys=keys,pilot_email=self._pilot_email)
                            self._verified = candidate
                            # Hard local cap. Do not use previously loaded keys after expiry.
                            self._usable_until = self._clock() + 120
                        except (ValueError,OSError,http.client.HTTPException):
                            pass
                    if candidate is None or self._clock() >= self._usable_until or kid not in candidate.keys:
                        raise ValueError()
            return candidate.verify(token, nonce=nonce, now=now)
        except (ValueError,TypeError,RecursionError):
            raise Denied() from None


class _IdentityOnly:
    issuer = ISSUER

    def __init__(self, audience):
        self.audience = audience
        self._key = os.urandom(32)

    def resolve(self, identity):
        if (identity.issuer,identity.audience)!=(self.issuer,self.audience):
            raise Denied()
        principal=hmac.new(self._key,b'aevrix.sandbox.oidc\0'+identity.subject.encode('ascii'),
                           hashlib.sha256).hexdigest()
        return AuthenticatedBuyer(principal, IDENTITY_ONLY)

    @staticmethod
    def active(buyer):
        return type(buyer) is AuthenticatedBuyer and buyer.customer==IDENTITY_ONLY


def from_sandbox_environment(env, *, form_post=False):
    """Exact private service only. Merely importing this module does not arm it."""
    if (env.get(ENABLE)!='1' or env.get('RENDER')!='true'
            or env.get('RENDER_SERVICE_TYPE')!='pserv' or env.get('RENDER_SERVICE_ID')!=PRIVATE_ID
            or any('STRIPE' in k and env[k] for k in env)):
        raise ValueError('exact payment-free private Sandbox required')
    audience=env.get(AUDIENCE)
    if not valid(audience,r'[0-9]{6,20}-[a-z0-9]{16,64}\.apps\.googleusercontent\.com'):
        raise ValueError('Google test web client configuration required')
    directory=_IdentityOnly(audience)
    verifier=GoogleKeyVerifier(audience)
    exchange=OidcCodeExchange(token_endpoint=TOKEN,client_id=audience,
                              client_secret=env.get(SECRET),redirect_uri=EDGE+RETURN)
    flow=LiveOidcFlow(token_verifier=verifier,directory=directory,authorize_url=AUTHORIZE,
                      redirect_uri=EDGE+RETURN,exchange_code=exchange,form_post=form_post)
    return SignInHttp(external_origin=EDGE,flow=flow,sessions=BuyerSessions(recheck=directory.active))
