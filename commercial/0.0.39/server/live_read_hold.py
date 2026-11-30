"""Render private commissioning mode. HTTP liveness only, no Stripe on startup."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
import re

from .live_key_probe import KEY
from .live_render_runtime import SERVICE


class Refused(ValueError):
    def __init__(self, stage):
        self.stage=stage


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
            or env.get('RENDER_SERVICE_ID')!=SERVICE):
        raise Refused('service_identity')
    if env.get('AEVRIX_PRIVATE_MODE')!='live-read-probe':
        raise Refused('commissioning_mode')
    if any(v for k,v in env.items() if k.startswith(
            ('AEVRIX_SANDBOX_','STRIPE_','GOOGLE_'))):
        raise Refused('mixed_environment')
    if any(v for k,v in env.items() if k.startswith('AEVRIX_LIVE_') and k!=KEY):
        raise Refused('extra_live_variables')
    key=env.get(KEY,'')
    if key and not re.fullmatch(r'rk_live_[A-Za-z0-9_]{24,}$',key):
        raise Refused('key_format')
    port=env.get('PORT','10000')
    if not re.fullmatch(r'[1-9][0-9]{0,4}',port) or not 1024<=int(port)<=65535:
        raise Refused('service_port')
    # This health-only listener is bound inside the exactly pinned PRIVATE
    # Render service. It never mounts sales or reads the network at startup.
    return '0.0.0.0',int(port)


def main():
    try:
        with HoldServer(service_settings(os.environ),HoldHandler) as server:
            print('Private AEVRIX diagnostic hold; no purchase routes.',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except Refused as exc:
        print('Private diagnostic hold refused; stage='+exc.stage,flush=True)
        return 3
    except OSError:
        print('Private diagnostic hold refused; stage=listener_bind',flush=True)
        return 3
    except (ValueError,TypeError,RuntimeError):
        print('Private diagnostic hold refused; stage=internal',flush=True)
        return 3


if __name__=='__main__':
    raise SystemExit(main())
