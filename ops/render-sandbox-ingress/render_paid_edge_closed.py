"""Paid Render edge for the staged AEVRIX cutover; no network or secrets."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from http import HTTPStatus
import os

SERVICE = 'srv-dc6deal6e07s73dk4lhg'
HOST = 'aevrix-webhook-sandbox-preflight.onrender.com'
HEALTH = b'aevrix paid edge: checkout closed\n'


class ClosedHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    server_version = 'AEVRIX'

    def log_message(self, *args):
        pass

    def reply(self, status, body=b''):
        self.send_response(status)
        self.send_header('Content-Type','text/plain; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Connection','close')
        self.end_headers()
        if body and self.command != 'HEAD':
            self.wfile.write(body)
        self.close_connection = True

    def route(self):
        if self.headers.get_all('Host') != [HOST]:
            return self.reply(HTTPStatus.BAD_REQUEST)
        if self.headers.get_all('Transfer-Encoding') or self.headers.get_all('Expect'):
            return self.reply(HTTPStatus.BAD_REQUEST)
        if self.path == '/healthz' and self.command in ('GET','HEAD'):
            if self.headers.get_all('Content-Length') not in (None,['0']):
                return self.reply(HTTPStatus.BAD_REQUEST)
            return self.reply(HTTPStatus.OK,HEALTH)
        if self.path in ('/v1/live/checkout','/v1/stripe/live/webhook','/v1/stripe/sandbox/webhook',
                         '/v1/live/license','/v1/live/download'):
            # No body or credentials read, no proxy, no "accepted" Stripe response.
            return self.reply(HTTPStatus.SERVICE_UNAVAILABLE)
        return self.reply(HTTPStatus.NOT_FOUND)

    do_HEAD = do_GET = do_POST = route


class ClosedServer(HTTPServer):
    request_queue_size = 32

    def get_request(self):
        sock, client = super().get_request()
        sock.settimeout(2)
        return sock, client


def main():
    env=os.environ
    if (env.get('RENDER') != 'true' or env.get('RENDER_SERVICE_ID') != SERVICE
            or env.get('RENDER_EXTERNAL_HOSTNAME') != HOST
            or any(k.startswith(('AEVRIX_', 'STRIPE_', 'GOOGLE_')) for k in env)):
        raise SystemExit('wrong or secret-bearing Render edge configuration')
    port=env.get('PORT','10000')
    if not port.isdecimal() or not 1024 <= int(port) < 65536:
        raise SystemExit('invalid Render port')
    with ClosedServer(('0.0.0.0', int(port)), ClosedHandler) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
