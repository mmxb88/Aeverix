"""WSGI routes for browser login, with short revocable server-side sessions.

The ingress must enforce HTTPS, canonical raw paths, request header bounds,
reject duplicate/framing headers, and redact callback query strings in logs.
Neither a public listener nor code exchange transport is started here.
"""
from dataclasses import dataclass
import re
import secrets
import threading
import time
from urllib.parse import parse_qsl, urlsplit

from remote_client import origin
from .beta import Denied
from .checkout_binding import AuthenticatedBuyer
from .gateway import Budget, Gateway
from .live_oidc_flow import COOKIE, _digest
from .live_webhooks import valid

SESSION = '__Host-aevrix-session'
SESSION_TTL = 600
MAX_SESSIONS = 2048
_TOKEN = r'[A-Za-z0-9_-]{43}'
START = '/v1/signin'
RETURN = '/v1/signin/callback'
STATUS = '/v1/signin/session'
LOGOUT = '/v1/signin/logout'
FORM = 'application/x-www-form-urlencoded'
MAX_FORM = 4096


def _cookie_header(name, value, age, same_site='Lax'):
    return f'{name}={value}; Path=/; Secure; HttpOnly; SameSite={same_site}; Max-Age={age}'


def _cookies(raw):
    if type(raw) is not str or len(raw) > 4096:
        raise Denied()
    result = {}
    for pair in raw.split(';') if raw else ():
        key, equals, value = pair.strip().partition('=')
        if (not equals or key in result
                or not valid(key, r"[!#$%&'*+.\x2d^_`|~A-Za-z0-9]{1,128}")
                or not valid(value, r'[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]{0,2048}')):
            raise Denied()
        result[key] = value
    return result


def _callback_query(raw, *, form_post=False):
    if (not valid(raw, r'[\x21-\x7e]{1,4096}')
            or re.search(r'%(?![0-9a-fA-F]{2})', raw)):
        raise Denied()
    pairs = parse_qsl(raw, keep_blank_values=True, strict_parsing=True,
                      encoding='utf-8', errors='strict', max_num_fields=8 if form_post else 3)
    result = dict(pairs)
    allowed = {'code', 'state', 'iss'}
    if form_post:
        allowed |= {'scope', 'authuser', 'prompt', 'hd'}
    if len(pairs) != len(result) or not {'code', 'state'} <= result.keys() or result.keys()-allowed:
        raise Denied()
    return result


@dataclass(frozen=True)
class _Session:
    buyer: AuthenticatedBuyer
    expires: float


class BuyerSessions:
    """Opaque short-lived cookies. A restart closes every session."""
    def __init__(self, *, recheck, clock=time.monotonic):
        if not callable(recheck):
            raise ValueError('trusted buyer recheck required')
        self._clock, self._recheck = clock, recheck
        self._rows, self._lock = {}, threading.Lock()

    def issue(self, buyer, previous=None):
        if (type(buyer) is not AuthenticatedBuyer
                or not valid(buyer.principal, r'[0-9a-f]{64}')
                or not valid(buyer.customer, r'cus_[A-Za-z0-9]{1,120}')
                or self._recheck(buyer) is not True):
            raise Denied()
        token = secrets.token_urlsafe(32)
        key, now = _digest(token), self._clock()
        with self._lock:
            self._rows = {k: s for k,s in self._rows.items() if s.expires > now}
            if valid(previous, _TOKEN):
                self._rows.pop(_digest(previous), None)
            if len(self._rows) >= MAX_SESSIONS or key in self._rows:
                raise Denied()
            self._rows[key] = _Session(buyer, now+SESSION_TTL)
        return token

    def resolve(self, token):
        if not valid(token, _TOKEN):
            raise Denied()
        key = _digest(token)
        with self._lock:
            row = self._rows.get(key)
            if row is None or row.expires <= self._clock():
                self._rows.pop(key, None)
                raise Denied()
        if self._recheck(row.buyer) is not True:
            self.drop(token)
            raise Denied()
        with self._lock:
            if self._rows.get(key) is not row or row.expires <= self._clock():
                raise Denied()
        return row.buyer

    def drop(self, token):
        if valid(token, _TOKEN):
            with self._lock:
                self._rows.pop(_digest(token), None)


class SignInHttp:
    def __init__(self, *, external_origin, flow, sessions):
        self.origin = origin(external_origin)
        self.host = urlsplit(self.origin).netloc.lower()
        if flow.redirect_uri != self.origin+RETURN:
            raise ValueError('login callback must match the exact HTTPS origin')
        self.flow, self.sessions = flow, sessions
        self.budget, self.slots = Budget(), threading.BoundedSemaphore(4)

    def __call__(self, env, start):
        def reply(code, *, extra=()):
            return Gateway.reply(start, code, extra=extra)
        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST', '').lower()!=self.host:
            return reply(400)
        path = env.get('PATH_INFO')
        form_post = self.flow.form_post and path == RETURN
        length = env.get('CONTENT_LENGTH', '')
        if (env.get('SCRIPT_NAME') or (not form_post and length not in ('', '0'))
                or any(k in env for k in ('HTTP_TRANSFER_ENCODING', 'HTTP_CONTENT_LENGTH',
                                           'HTTP_AUTHORIZATION', 'HTTP_RANGE'))):
            return reply(400)
        methods = {START:'GET', RETURN:'POST' if form_post else 'GET', STATUS:'GET', LOGOUT:'POST'}
        if path not in methods:
            return reply(404)
        if env.get('REQUEST_METHOD') != methods[path]:
            return reply(405, extra=(('Allow',methods[path]),))
        request_origin = env.get('HTTP_ORIGIN')
        if ((path == LOGOUT and request_origin != self.origin)
                or (form_post and request_origin not in (None, 'null', self.flow.verifier.issuer))
                or (not form_post and path != LOGOUT and request_origin not in (None, self.origin))):
            return reply(403)
        raw = env.get('QUERY_STRING', '')
        if raw and (path != RETURN or form_post):
            return reply(400)
        if not self.budget.admit():
            return reply(429)
        if not self.slots.acquire(blocking=False):
            return reply(503)
        try:
            cookies = _cookies(env.get('HTTP_COOKIE', ''))
            session = cookies.get(SESSION)
            if path == START:
                result = self.flow.begin()
                return reply(303, extra=(('Location',result.location),('Set-Cookie',result.set_cookie)))
            if path == LOGOUT:
                self.sessions.drop(session)
                return reply(200, extra=(('Set-Cookie',_cookie_header(SESSION,'',0)),))
            if path == STATUS:
                self.sessions.resolve(session)
                return reply(200)
            if form_post:
                if (env.get('CONTENT_TYPE') != FORM or not valid(length,r'[1-9][0-9]{0,3}')
                        or int(length)>MAX_FORM):
                    return reply(400)
                data = env['wsgi.input'].read(int(length))
                if len(data)!=int(length):
                    return reply(400)
                raw = data.decode('ascii')
            args = _callback_query(raw, form_post=form_post)
            if 'iss' in args and args['iss'] != self.flow.verifier.issuer:
                raise Denied()
            buyer = self.flow.finish(state=args['state'], browser_cookie=cookies.get(COOKIE), code=args['code'])
            token = self.sessions.issue(buyer, previous=session)
            return reply(303, extra=(('Location', STATUS),
                                    ('Set-Cookie',_cookie_header(COOKIE,'',0,'None' if form_post else 'Lax')),
                                    ('Set-Cookie',_cookie_header(SESSION,token,SESSION_TTL))))
        except (Denied, ValueError, UnicodeError):
            return reply(401)
        except Exception:
            return reply(503)
        finally:
            self.slots.release()
