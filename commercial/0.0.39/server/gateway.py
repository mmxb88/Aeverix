"""Private sandbox WSGI application; no public listener or automatic deployment."""
from collections import deque
import json
import re
import threading
import time
from http import HTTPStatus
from urllib.parse import urlsplit
from license_guard import LicenseError
from remote_client import origin
from .beta import Beta, Denied
from .invitations import Invitations, MAX_BINDINGS


class Budget:
    """Single-process rolling admission window. Never retains bearer tokens."""
    def __init__(self, total=60, identity=6, window=60, clock=time.monotonic):
        if any(type(x) is not int for x in (total, identity, window)) or not (1 <= identity <= total <= 600 and 1 <= window <= 3600):
            raise ValueError('invalid admission budget')
        self.total, self.identity, self.window, self.clock = total, identity, window, clock
        self.attempts = deque()
        self.identities = {}
        self.lock = threading.Lock()

    def _prune(self, queue, now):
        while queue and queue[0] <= now - self.window:
            queue.popleft()

    def admit(self, subscription=None):
        with self.lock:
            now = self.clock()
            if subscription is None:
                queue, limit = self.attempts, self.total
            else:
                # Only authenticated subscription IDs enter this bounded table.
                for key, q in list(self.identities.items()):
                    self._prune(q, now)
                    if not q: del self.identities[key]
                if subscription not in self.identities and len(self.identities) >= MAX_BINDINGS:
                    return False
                queue = self.identities.setdefault(subscription, deque())
                limit = self.identity
            self._prune(queue, now)
            if len(queue) >= limit: return False
            queue.append(now)
            return True


class Gateway:
    """WSGI boundary behind independently secured HTTPS ingress.

    The trusted WSGI server must reject duplicate/framing headers and ambiguous
    raw targets before normalization, and set wsgi.url_scheme from trusted TLS.
    Never derives TLS or identity from forwarded client headers.
    """
    def __init__(self, beta, external_origin, *, workers=2, budget=None):
        if not isinstance(beta, Beta) or not isinstance(beta.registry, Invitations):
            raise ValueError('persistent sandbox registry required')
        if type(workers) is not int or not 1 <= workers <= 4:
            raise ValueError('invalid worker ceiling')
        self.beta = beta
        self.host = urlsplit(origin(external_origin)).netloc.lower()
        self.slots = threading.BoundedSemaphore(workers)
        self.budget = budget if budget is not None else Budget()

    @staticmethod
    def reply(start, status, body=b'', kind='text/plain', extra=()):
        start(f'{status} {HTTPStatus(status).phrase}', [
            ('Content-Type', kind), ('Content-Length', str(len(body))),
            ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
            ('Referrer-Policy', 'no-referrer'), *extra])
        return [body]

    def __call__(self, env, start):
        def reply(status, body=b'', kind='text/plain', extra=()):
            return self.reply(start, status, body, kind, extra)
        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST', '').lower() != self.host:
            return reply(400)
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING') or
                any(k in env for k in ('HTTP_ORIGIN', 'HTTP_TRANSFER_ENCODING', 'HTTP_RANGE', 'HTTP_CONTENT_LENGTH')) or
                env.get('CONTENT_LENGTH', '') not in ('', '0')):
            return reply(400)
        path = env.get('PATH_INFO')
        methods = {'/healthz':'GET', '/v1/license':'POST', '/v1/download':'GET'}
        if path not in methods: return reply(404)
        if env.get('REQUEST_METHOD') != methods[path]:
            return reply(405, extra=(('Allow', methods[path]),))
        if path == '/healthz': return reply(200, b'ok\n')
        # Global attempt rate includes malformed and unauthorized credentials.
        if not self.budget.admit(): return reply(429, extra=(('Retry-After',str(self.budget.window)),))
        auth = env.get('HTTP_AUTHORIZATION', '')
        if not isinstance(auth,str) or not re.fullmatch(r'Bearer [A-Za-z0-9_-]{43}',auth):
            return reply(401)
        token = auth[7:]
        if not self.slots.acquire(blocking=False): return reply(503, extra=(('Retry-After','1'),))
        event = 'license_issue' if path == '/v1/license' else 'download'
        s = None
        def audited_reply(status, body=b'', kind='text/plain', extra=(), identity=None):
            if s is None:
                return reply(status, body, kind, extra)
            try:
                self.beta.registry.record_access(event, s, 'allowed' if status == 200 else 'error' if status >= 500 else 'denied', token=token, identity=identity)
            except Denied:
                return reply(403)
            except Exception:
                return reply(503)
            return reply(status, body, kind, extra)
        try:
            try: c,s = self.beta.auth(token)
            except Denied: return reply(401)
            if not self.budget.admit(s): return reply(429, extra=(('Retry-After',str(self.budget.window)),))
            if path == '/v1/license':
                if 'HTTP_X_AEVRIX_LICENSE' in env: return audited_reply(400)
                body = json.dumps({'license':self.beta.issue(c,s)}, separators=(',',':')).encode('ascii')
                kind, extra = 'application/json', ()
            else:
                lic = env.get('HTTP_X_AEVRIX_LICENSE', '')
                if not isinstance(lic,str) or len(lic)>2048 or not re.fullmatch(r'[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',lic):
                    return audited_reply(401)
                body = self.beta.download(c,s,lic)
                kind = 'application/zip'
                extra = (('X-Archive-SHA256',self.beta.digest),('Content-Disposition','attachment; filename="aevrix-professional-beta.zip"'))
            if self.beta.auth(token) != (c,s): raise Denied()
            return audited_reply(200, body, kind, extra, identity=(c,s))
        except (Denied, LicenseError): return audited_reply(403)
        except Exception: return audited_reply(503)
        finally: self.slots.release()
