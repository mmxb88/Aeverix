"""Render public Stripe Live relay. Checkout, login and delivery remain closed."""
from base64 import b64decode
from binascii import Error as Base64Error
import os
import re
from urllib.parse import urlsplit

from .live_ingress_rehearsal import _STATUSES
from .live_webhook_http import PATH
from .live_webhook_relay import AUTH, LiveWebhookRelay
from .render_ingress_rehearsal import Closed, QuietBoundedServer
from .sandbox_render_edge import handler, verify_env

_PREFIX = 'AEVRIX_LIVE_EDGE_'
_FIELDS = frozenset(_PREFIX + n for n in ('MODE', 'PUBLIC_ORIGIN', 'CERT_B64', 'CERT_SHA256', 'GRANT'))
_CLOSED = frozenset(('/v1/live/checkout', '/v1/live/license', '/v1/live/download',
    '/v1/stripe/sandbox/webhook', '/v1/signin', '/v1/signin/callback',
    '/v1/signin/session', '/v1/signin/logout'))


def production_host(origin):
    """The Render identification URL is never the Live webhook origin."""
    local = urlsplit(origin)
    host = local.hostname or ''
    pattern = r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}'
    if (origin != 'https://'+host or len(host)>253 or not re.fullmatch(pattern, host)
            or host.endswith('.onrender.com') or host == 'onrender.com'
            or any(word in host.split('.')[0] for word in ('sandbox', 'preflight', 'staging', 'test'))):
        raise ValueError('canonical dedicated production HTTPS origin required')
    return host


def build(env):
    """Link only to the exact private receiver; never load a Stripe API key."""
    verify_env(env)
    n = env.get('PORT', '10000')
    if not re.fullmatch(r'[1-9][0-9]{3,4}', n) or not 1024 <= int(n) <= 65535:
        raise ValueError('wrong Render HTTP port')
    port = int(n)
    names = {k for k in env if k.startswith(('AEVRIX_', 'STRIPE_', 'GOOGLE_'))}
    if names != _FIELDS or env[_PREFIX+'MODE'] != 'webhook-only':
        return port, Closed, False
    try:
        host = production_host(env[_PREFIX+'PUBLIC_ORIGIN'])
        encoded = env[_PREFIX+'CERT_B64']
        if not 1 <= len(encoded) <= 21848:
            return port, Closed, False
        relay = LiveWebhookRelay(public_host=host, grant=env[_PREFIX+'GRANT'],
            certificate=b64decode(encoded, validate=True), certificate_sha256=env[_PREFIX+'CERT_SHA256'])
    except (ValueError, OSError, TypeError, Base64Error):
        return port, Closed, False

    def forward(request):
        responses = []
        def start(status, headers):
            responses.append((int(status.split()[0]), dict(headers)))
        body = b''.join(relay(request, start))
        if (body or len(responses) != 1 or responses[0][0] not in _STATUSES
                or responses[0][1].get('Cache-Control') != 'no-store'):
            return 503
        return responses[0][0]

    base = handler(forward, host=host, route=PATH, extra_forbidden=(AUTH.lower(),), label='LIVE')
    class LiveWebhookOnly(base):
        server_version = 'AEVRIX'

        def do_GET(self):
            if self.valid_metadata() is not None:
                return self.reply(400)
            if self.path == '/healthz':
                # Liveness only. A verified Stripe delivery is a separate gate.
                return self.reply(200, b'aevrix live webhook relay; checkout closed\n')
            return self.reply(503 if self.path in _CLOSED else 404)
        do_HEAD = do_GET

        def do_POST(self):
            if self.path in _CLOSED:
                return self.reply(503 if self.valid_metadata() is None else 400)
            return super().do_POST()
    return port, LiveWebhookOnly, True


def main():
    try:
        port, route, armed = build(os.environ)
        with QuietBoundedServer(('0.0.0.0', port), route) as listener:
            print('AEVRIX edge: ' + ('Live relay configured; checkout closed' if armed else 'closed'), flush=True)
            listener.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, TypeError):
        print('AEVRIX edge startup refused.', flush=True)
        return 3
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
