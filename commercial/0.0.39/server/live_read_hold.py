"""Render private commissioning mode. HTTP liveness only, no Stripe on startup."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import re

from .live_key_probe import KEY
from .live_private_start import DISCOVERY, private_address
from .live_render_runtime import SERVICE


class HoldHandler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.0'

    def answer(self):
        code=200 if self.command in ('HEAD','GET') and self.path=='/healthz' else 503
        self.send_response_only(code)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length','0')
        self.send_header('Connection','close')
        self.end_headers()
        self.close_connection=True

    do_HEAD=do_GET=do_POST=do_PUT=do_DELETE=do_PATCH=answer

    def log_message(self,*args):
        pass


class HoldServer(HTTPServer):
    def get_request(self):
        request, address=super().get_request()
        request.settimeout(3)
        return request,address

    def handle_error(self,*args):
        pass


def service_settings(env):
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=SERVICE
            or env.get('RENDER_DISCOVERY_SERVICE')!=DISCOVERY
            or env.get('AEVRIX_PRIVATE_MODE')!='live-read-probe'):
        raise ValueError('unexpected Render identity or mode')
    if any(v for k,v in env.items() if k.startswith(
            ('AEVRIX_SANDBOX_','STRIPE_','GOOGLE_'))):
        raise ValueError('sandbox or ambiguous credentials forbidden')
    if any(v for k,v in env.items() if k.startswith('AEVRIX_LIVE_') and k!=KEY):
        raise ValueError('additional Live credentials forbidden')
    key=env.get(KEY,'')
    if key and not re.fullmatch(r'rk_live_[A-Za-z0-9_]{24,}$',key):
        raise ValueError('restricted Live key required')
    port=env.get('PORT','10000')
    if not re.fullmatch(r'[1-9][0-9]{0,4}',port) or not 1024<=int(port)<=65535:
        raise ValueError('invalid private service port')
    return private_address(env),int(port)


def main():
    try:
        with HoldServer(service_settings(os.environ),HoldHandler) as server:
            print('Private AEVRIX diagnostic hold; no purchase routes.',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError,ValueError,TypeError,RuntimeError):
        print('Private diagnostic hold refused; no purchase routes.',flush=True)
        return 3


if __name__=='__main__':
    raise SystemExit(main())
