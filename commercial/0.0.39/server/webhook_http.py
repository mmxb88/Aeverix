"""Isolated Sandbox webhook WSGI boundary. No listener or fulfillment."""
import re
import threading
from http import HTTPStatus

from .webhooks import Inbox, MAX_BODY, Rejected


class WebhookEndpoint:
    def __init__(self, inbox, secret, host, *, workers=2, clock=None):
        if not isinstance(inbox, Inbox):
            raise ValueError('private inbox required')
        if not isinstance(secret, str) or not re.fullmatch(r'whsec_[A-Za-z0-9_]{16,200}', secret):
            raise ValueError('invalid endpoint secret')
        if not isinstance(host, str) or not re.fullmatch(r'[a-z0-9.-]{1,253}(?::[0-9]{1,5})?', host):
            raise ValueError('invalid expected host')
        if type(workers) is not int or not 1 <= workers <= 4:
            raise ValueError('invalid worker ceiling')
        self.inbox, self._secret, self.host, self.clock = inbox, secret, host, clock
        self.slots = threading.BoundedSemaphore(workers)

    def __call__(self, env, start):
        def reply(status, extra=()):
            start(f'{status} {HTTPStatus(status).phrase}', [
                ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
                *([] if status == 204 else [('Content-Length', '0')]), *extra])
            return [b'']

        # Only trusted ingress may set the WSGI TLS scheme. Never trust forwarding headers.
        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST') != self.host:
            return reply(400)
        if env.get('PATH_INFO') != '/v1/stripe/webhook':
            return reply(404)
        if env.get('REQUEST_METHOD') != 'POST':
            return reply(405, (('Allow', 'POST'),))
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING') or
                any(k in env for k in ('HTTP_TRANSFER_ENCODING', 'HTTP_CONTENT_LENGTH',
                                       'HTTP_CONTENT_ENCODING', 'HTTP_ORIGIN', 'HTTP_CONTENT_TYPE'))):
            return reply(400)
        media = env.get('CONTENT_TYPE', '')
        if not isinstance(media, str) or not re.fullmatch(r'application/json(?:;\s*charset=utf-8)?', media, re.I):
            return reply(415)
        length = env.get('CONTENT_LENGTH', '')
        if not isinstance(length, str) or not re.fullmatch(r'[1-9][0-9]{0,9}', length):
            return reply(400)
        size = int(length)
        if size > MAX_BODY:
            return reply(413)
        sig = env.get('HTTP_STRIPE_SIGNATURE')
        if not isinstance(sig, str) or not 1 <= len(sig) <= 2048:
            return reply(400)
        if not self.slots.acquire(blocking=False):
            return reply(503, (('Retry-After', '1'),))
        try:
            try:
                raw = env['wsgi.input'].read(size)
                if type(raw) is not bytes or len(raw) != size:
                    return reply(400)
            except Exception:
                return reply(400)
            try:
                now = self.clock() if self.clock is not None else None
                result = self.inbox.receive(raw, sig, self._secret, now=now)
            except Rejected:
                return reply(400)
            except Exception:
                return reply(503, (('Retry-After', '1'),))
            if result not in ('queued', 'duplicate', 'ignored'):
                return reply(503)
            # receive has exited its committing SQLite context before returning.
            return reply(204)
        finally:
            self.slots.release()
