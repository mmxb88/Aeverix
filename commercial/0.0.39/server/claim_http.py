"""Private Sandbox claim WSGI boundary. No listener or customer authentication service."""
from collections import deque
from http import HTTPStatus
import json
import re
import threading
import time

from license_guard import ref
from .beta import Denied
from .delivery import Claims
from .invitations import Invitations, digest
from .webhooks import Inbox


class ClaimEndpoint:
    def __init__(self, claims, inbox, store, get, price, product, host, *, workers=2,
                 limit=30, window=60, clock=time.monotonic):
        if (not isinstance(claims, Claims) or not isinstance(inbox, Inbox)
                or not isinstance(store, Invitations) or store.audit is None
                or store.checkpoint is None or not callable(get)
                or not ref(price, 'price_') or not ref(product, 'prod_')):
            raise ValueError('audited Sandbox configuration required')
        if not isinstance(host, str) or not re.fullmatch(r'[a-z0-9.-]{1,253}(?::[0-9]{1,5})?', host):
            raise ValueError('invalid expected host')
        if (any(type(x) is not int for x in (workers, limit, window))
                or not 1 <= workers <= 4 or not 1 <= limit <= 60 or not 1 <= window <= 3600):
            raise ValueError('invalid admission limits')
        self.claims, self.inbox, self.store, self.get = claims, inbox, store, get
        self.price, self.product, self.host = price, product, host
        self.limit, self.window, self.clock = limit, window, clock
        self.slots = threading.BoundedSemaphore(workers)
        self.lock, self.attempts = threading.Lock(), deque()

    def _admit(self):
        with self.lock:
            now = self.clock()
            while self.attempts and self.attempts[0] <= now-self.window:
                self.attempts.popleft()
            if len(self.attempts) >= self.limit:
                return False
            self.attempts.append(now)
            return True

    def __call__(self, env, start):
        def reply(status, body=b'', extra=()):
            start(f'{status} {HTTPStatus(status).phrase}', [
                ('Content-Type', 'application/json' if status == 200 else 'text/plain'),
                ('Content-Length', str(len(body))), ('Cache-Control', 'no-store'),
                ('Pragma', 'no-cache'), ('Referrer-Policy', 'no-referrer'),
                ('X-Content-Type-Options', 'nosniff'), *extra])
            return [body]

        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST') != self.host:
            return reply(400)
        if env.get('PATH_INFO') != '/v1/claim':
            return reply(404)
        if env.get('REQUEST_METHOD') != 'POST':
            return reply(405, extra=(('Allow', 'POST'),))
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING')
                or env.get('CONTENT_LENGTH', '') not in ('', '0')
                or any(k in env for k in ('HTTP_TRANSFER_ENCODING', 'HTTP_CONTENT_LENGTH',
                    'HTTP_CONTENT_ENCODING', 'HTTP_ORIGIN', 'HTTP_COOKIE', 'HTTP_RANGE',
                    'HTTP_X_AEVRIX_LICENSE'))):
            return reply(400)
        if not self._admit():
            return reply(429, extra=(('Retry-After', str(self.window)),))
        auth = env.get('HTTP_AUTHORIZATION', '')
        if not isinstance(auth, str) or not re.fullmatch(r'Bearer [0-9a-f]{64}\.[A-Za-z0-9_-]{43}', auth):
            return reply(403)
        if not self.slots.acquire(blocking=False):
            return reply(503, extra=(('Retry-After', '1'),))
        try:
            token = self.claims.claim(auth[7:], self.inbox, self.store, self.get, self.price, self.product)
            digest(token)
            return reply(200, json.dumps({'invitation': token}, separators=(',', ':')).encode('ascii'))
        except Denied:
            return reply(403)
        except Exception:
            return reply(503, extra=(('Retry-After', '1'),))
        finally:
            self.slots.release()
