"""Private Live webhook WSGI boundary; no listener, fulfilment or Stripe writes."""
import re
import threading
from http import HTTPStatus

from .live_webhooks import LiveInbox, MAX_BODY, Rejected

PATH = '/v1/stripe/live/webhook'


class LiveWebhookEndpoint:
    def __init__(self, inbox, host, *, workers=2, clock=None):
        if type(inbox) is not LiveInbox:
            raise ValueError('Live inbox required')
        if type(host) is not str or not re.fullmatch(r'[a-z0-9.-]{1,253}(?::[0-9]{1,5})?', host):
            raise ValueError('invalid expected host')
        if type(workers) is not int or not 1 <= workers <= 4:
            raise ValueError('invalid worker ceiling')
        self.inbox, self.host, self.clock = inbox, host, clock
        self.slots = threading.BoundedSemaphore(workers)

    def __call__(self, env, start):
        def reply(status, extra=()):
            start(f'{status} {HTTPStatus(status).phrase}', [
                ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
                *([] if status == 204 else [('Content-Length', '0')]), *extra])
            return [b'']

        # The trusted ingress, not a forwarded client header, establishes HTTPS.
        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST') != self.host:
            return reply(400)
        if env.get('PATH_INFO') != PATH:
            return reply(404)
        if env.get('REQUEST_METHOD') != 'POST':
            return reply(405, (('Allow', 'POST'),))
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING') or
                any(k in env for k in ('HTTP_TRANSFER_ENCODING', 'HTTP_CONTENT_LENGTH',
                                       'HTTP_CONTENT_ENCODING', 'HTTP_ORIGIN', 'HTTP_CONTENT_TYPE'))):
            return reply(400)
        media = env.get('CONTENT_TYPE', '')
        if type(media) is not str or not re.fullmatch(r'application/json(?:;\s*charset=utf-8)?', media, re.I):
            return reply(415)
        length = env.get('CONTENT_LENGTH', '')
        if type(length) is not str or not re.fullmatch(r'[1-9][0-9]{0,9}', length):
            return reply(400)
        size = int(length)
        if size > MAX_BODY:
            return reply(413)
        sig = env.get('HTTP_STRIPE_SIGNATURE')
        if type(sig) is not str or not 1 <= len(sig) <= 2048:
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
                result = self.inbox.receive(raw, sig, now=now)
            except Rejected:
                return reply(400)
            except Exception:
                return reply(503, (('Retry-After', '1'),))
            if result not in ('queued', 'duplicate', 'ignored'):
                return reply(503, (('Retry-After', '1'),))
            return reply(204)
        finally:
            self.slots.release()
