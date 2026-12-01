"""Render public Stripe Live relay. Checkout, login and delivery remain closed."""
from base64 import b64decode
from binascii import Error as Base64Error
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

from .live_billing_return import respond as billing_return
from .live_google_identity import IdentityEdge, identity_grant, mount
from .live_ingress_rehearsal import _STATUSES
from .live_webhook_http import PATH
from .live_webhook_relay import AUTH, LiveWebhookRelay
from .render_ingress_rehearsal import QuietBoundedServer
from .sandbox_render_edge import handler

_PREFIX = 'AEVRIX_LIVE_EDGE_'
_FIELDS = frozenset(_PREFIX + n for n in ('MODE', 'PUBLIC_ORIGIN', 'CERT_B64', 'CERT_SHA256', 'GRANT'))
_CLOSED = frozenset(('/v1/live/checkout', '/v1/live/license', '/v1/live/download',
    '/v1/stripe/sandbox/webhook', '/v1/signin', '/v1/signin/callback',
    '/v1/signin/session', '/v1/signin/logout'))


HOST = 'aevrix-billing.onrender.com'
SERVICE = 'srv-dc6tl0d9fdbs7399i3gg'


class Closed(BaseHTTPRequestHandler):
    server_version = 'AEVRIX'
    sys_version = ''
    def log_message(self, *_):
        pass
    def route(self):
        if self.headers.get_all('Host') != [HOST] or self.headers.get_all('Transfer-Encoding'):
            status, body = 400, b''
        elif self.path == '/healthz' and self.command in ('GET', 'HEAD'):
            status, body = 200, b'aevrix production gateway: checkout closed\n'
        else:
            status, body = 503, b''
        self.send_response_only(status, HTTPStatus(status).phrase)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.close_connection = True
        if body and self.command != 'HEAD':
            self.wfile.write(body)
    do_GET = do_HEAD = do_POST = route


def verify_env(env):
    if (env.get('RENDER') != 'true' or env.get('RENDER_SERVICE_TYPE') != 'web'
            or env.get('RENDER_SERVICE_ID') != SERVICE or env.get('RENDER_EXTERNAL_HOSTNAME') != HOST
            or env.get('RENDER_EXTERNAL_URL') != 'https://'+HOST):
        raise ValueError('the dedicated Live gateway is required')


def production_host(origin):
    if origin != 'https://'+HOST:
        raise ValueError('canonical dedicated production HTTPS origin required')
    return HOST


def build(env):
    """Link only to the exact private receiver; never load a Stripe API key."""
    verify_env(env)
    n = env.get('PORT', '10000')
    if not re.fullmatch(r'[1-9][0-9]{3,4}', n) or not 1024 <= int(n) <= 65535:
        raise ValueError('wrong Render HTTP port')
    port = int(n)
    names = {k for k in env if k.startswith(('AEVRIX_', 'STRIPE_', 'GOOGLE_'))}
    if names != _FIELDS or env[_PREFIX+'MODE'] not in ('webhook-only','webhook-and-identity','checkout-operator-pilot','delivery-operator-pilot'):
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
            if env[_PREFIX+'MODE'] in ('checkout-operator-pilot','delivery-operator-pilot') and billing_return(self,host):
                return
            if self.valid_metadata() is not None:
                return self.reply(400)
            if self.path == '/healthz':
                # Liveness only. A verified Stripe delivery is a separate gate.
                return self.reply(200, b'aevrix live webhook relay; checkout closed\n')
            return self.reply(503 if self.path in _CLOSED else 404)
        do_HEAD = do_GET

        def do_POST(self):
            if env[_PREFIX+'MODE'] in ('checkout-operator-pilot','delivery-operator-pilot') and billing_return(self,host):
                return
            if self.path in _CLOSED:
                return self.reply(503 if self.valid_metadata() is None else 400)
            return super().do_POST()
    if env[_PREFIX+'MODE'] in ('webhook-and-identity','checkout-operator-pilot','delivery-operator-pilot'):
        pilot=env[_PREFIX+'MODE']=='checkout-operator-pilot'
        delivery=env[_PREFIX+'MODE']=='delivery-operator-pilot'
        identity=IdentityEdge(grant=identity_grant(env[_PREFIX+'GRANT']),
            certificate=b64decode(env[_PREFIX+'CERT_B64'],validate=True).decode('ascii'),form_post=True,checkout=pilot,delivery=delivery)
        return port,mount(identity,base=LiveWebhookOnly,checkout=pilot,delivery=delivery),True
    return port, LiveWebhookOnly, True


def main():
    try:
        port, route, armed = build(os.environ)
        with QuietBoundedServer(('0.0.0.0', port), route) as listener:
            print('AEVRIX edge: ' + ('Live relay configured; checkout closed' if armed else 'closed'), flush=True)
            if armed and os.getenv(_PREFIX+'MODE')=='webhook-and-identity':
                print('AEVRIX edge: Google identity enabled; Checkout closed',flush=True)
            listener.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, TypeError):
        print('AEVRIX edge startup refused.', flush=True)
        return 3
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
