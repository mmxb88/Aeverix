"""Closed-by-default Render entry point for one synthetic notification rehearsal."""
import base64
import binascii
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import re
import time

from .live_ingress_rehearsal import mount
from .live_webhook_http import PATH
from .live_webhook_relay import LiveWebhookRelay
from .sandbox_render_edge import PUBLIC, verify_env

HEALTH = b'aevrix paid edge: checkout closed\n'
PREFIX = 'AEVRIX_REHEARSAL_'
FIELDS = tuple(PREFIX + name for name in ('MODE','UNTIL','BODY_SHA256','CERT_B64','CERT_SHA256','GRANT'))
CLOSED = frozenset((PATH, '/v1/stripe/sandbox/webhook', '/v1/live/checkout',
                    '/v1/live/license', '/v1/live/download'))


class Closed(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    server_version = 'AEVRIX'

    def log_message(self, *_):
        pass

    def route(self):
        if (self.headers.get_all('Host') != [PUBLIC] or self.headers.get_all('Transfer-Encoding')
                or self.headers.get_all('Expect')):
            status, body = 400, b''
        elif self.path == '/healthz' and self.command in ('GET','HEAD'):
            status, body = 200, HEALTH
        else:
            status, body = (503 if self.path in CLOSED else 404), b''
        self.send_response_only(status, HTTPStatus(status).phrase)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Connection', 'close')
        self.end_headers()
        self.close_connection = True
        if body and self.command != 'HEAD':
            self.wfile.write(body)

    do_GET = do_HEAD = do_POST = route


class QuietBoundedServer(HTTPServer):
    request_queue_size = 16

    def get_request(self):
        sock, ip = super().get_request()
        sock.settimeout(4)
        return sock, ip

    def handle_error(self, *_):
        pass


def build(env, *, clock=time.time):
    """Returns (port, handler, armed). No DNS, provider, or private disk I/O at boot."""
    verify_env(env)
    port = env.get('PORT', '10000')
    if not re.fullmatch(r'[1-9][0-9]{3,4}', port) or not 1024 <= int(port) <= 65535:
        raise ValueError('wrong Render HTTP port')
    port = int(port)
    # Configuration is exact; no existing AEVRIX, Google or Stripe keys are read.
    supplied = {key for key in env if key.startswith(('AEVRIX_', 'STRIPE_', 'GOOGLE_'))}
    if supplied != set(FIELDS) or env[FIELDS[0]] != 'synthetic-one':
        return port, Closed, False
    _, deadline, digest, encoded, cert_pin, grant = (env[key] for key in FIELDS)
    try:
        if not re.fullmatch(r'[1-9][0-9]{9}', deadline) or not 1 <= len(encoded) <= 21848:
            raise ValueError('invalid rehearsal material')
        cert = base64.b64decode(encoded, validate=True)
        relay = LiveWebhookRelay(public_host=PUBLIC,grant=grant,certificate=cert,certificate_sha256=cert_pin)
        return port, mount(relay,fixture_sha256=digest,deadline=int(deadline),clock=clock), True
    except (ValueError, TypeError, OSError, binascii.Error):
        return port, Closed, False


def main():
    try:
        port, app, armed = build(os.environ)
        with QuietBoundedServer(('0.0.0.0',port),app) as listener:
            print('AEVRIX rehearsal: ' + ('synthetic only; checkout closed' if armed else 'closed'),flush=True)
            listener.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError,ValueError,TypeError):
        print('AEVRIX rehearsal startup refused.',flush=True)
        return 3
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
