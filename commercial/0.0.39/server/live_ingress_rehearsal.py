"""Short-lived, one-fixture-only adapter; no deploy/start or payment capability."""
from hashlib import sha256
from hmac import compare_digest
import re
import time

from .live_webhook_http import PATH
from .live_webhook_relay import AUTH, LiveWebhookRelay
from .sandbox_render_edge import PUBLIC, handler

_CLOSED = frozenset(('/v1/live/checkout', '/v1/live/license', '/v1/live/download',
                     '/v1/stripe/sandbox/webhook'))
MAX_LEASE = 900
_STATUSES = frozenset((204, 400, 403, 415, 503))


def mount(relay, *, fixture_sha256, deadline, clock=time.time):
    """Wrap verified HTTPS-origin transport for a named, isolated rehearsal.

    The parent handler maps the original HTTP request to a clean WSGI envelope.
    HTTPS is established by the operator's listener/managed HTTPS boundary;
    this function never derives trust from a client forwarding header. The
    private listener remains responsible for the fixture's provider signature.
    """
    if (type(relay) is not LiveWebhookRelay or relay.host != PUBLIC or
            type(fixture_sha256) is not str or not re.fullmatch('[0-9a-f]{64}', fixture_sha256)
            or type(deadline) is not int):
        raise ValueError('exact rehearsal relay, digest and UTC deadline required')
    now = clock()
    if not now < deadline <= now + MAX_LEASE:
        raise ValueError('rehearsal lease must expire within 15 minutes')

    def forward(env):
        if clock() >= deadline:
            return 503
        # The parent has already bounded and buffered the body. Keep exact bytes
        # and refuse even validly signed requests outside the one fixture.
        source = env['wsgi.input']
        if not compare_digest(sha256(source.getbuffer()).hexdigest(), fixture_sha256):
            return 403
        captured = []
        def start(status, headers):
            captured.append((int(status.split()[0]), dict(headers)))
        body = b''.join(relay(env, start))
        if (body or len(captured) != 1 or captured[0][0] not in _STATUSES
                or captured[0][1].get('Cache-Control') != 'no-store'):
            return 503
        return captured[0][0]

    base = handler(forward, route=PATH, extra_forbidden=(AUTH.lower(),), label='REHEARSAL')
    class Rehearsal(base):
        def do_GET(self):
            if self.valid_metadata() is not None:
                return self.reply(400)
            if self.path == '/healthz':
                return self.reply(200, b'aevrix relay rehearsal: checkout closed\n')
            if self.path in _CLOSED:
                return self.reply(503)
            return self.reply(404)
        do_HEAD = do_GET

        def do_POST(self):
            if self.path in _CLOSED:
                return self.reply(503 if self.valid_metadata() is None else 400)
            if clock() >= deadline:
                return self.reply(503)
            return super().do_POST()
    return Rehearsal
