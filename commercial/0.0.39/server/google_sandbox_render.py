"""Bounded, reversible Render entry points for the identity-only pilot."""
from http import HTTPStatus
import io
import os
from pathlib import Path
import re
import ssl
import time

from .google_sandbox_login import PRIVATE_ID, from_sandbox_environment
from .google_sandbox_relay import AUTH, IdentityEdge, METHODS, PRIVATE_PORT, PUBLIC_HOST, protect_private
from .live_oidc_http import FORM, MAX_FORM, RETURN
from .sandbox_render_edge import QuietServer, ROUTE, handler, verify_env

EXPIRY = 'AEVRIX_SANDBOX_OIDC_UNTIL'
GRANT = 'AEVRIX_SANDBOX_OIDC_RELAY_GRANT'
ROOT = Path('/etc/secrets')
MAX_LIFE = 1800


def lease(value, clock=time.time):
    if not isinstance(value,str) or not re.fullmatch(r'[0-9]{10}',value):
        raise ValueError('fixed whole-second UTC deadline required')
    end = int(value)
    now = clock()
    if not now < end <= now + MAX_LIFE:
        raise ValueError('deadline must be within 30 minutes')
    return end


def mount(app, *, deadline, private=False, clock=time.time, form_post=False):
    """Extend the disabled edge or construct a private TLS-only request handler."""
    base = handler(None)
    class Pilot(base):
        def _parse_identity(self):
            raw=self.raw_requestline
            match=re.fullmatch(rb'(GET|POST) (/[^\x00-\x20#]{0,4140}) HTTP/1\.[01]\r\n',raw)
            if not match:
                return None
            method=match[1].decode('ascii')
            try:
                rawtarget=match[2].decode('ascii')
            except UnicodeDecodeError:
                return None
            path, sep, query=rawtarget.partition('?')
            posted=form_post and path==RETURN
            if path not in METHODS or method!=('POST' if posted else METHODS[path]) or (sep and (posted or path!=RETURN)):
                return None
            rows=list(self.headers.raw_items())
            names=[k.lower() for k,_ in rows]
            if (len(names)>40 or len(set(names))!=len(names)
                    or sum(len(k)+len(v) for k,v in rows)>8192
                    or any(not re.fullmatch(r'[\x20-\x7e]*',v) for _,v in rows)
                    or self.headers.get_all('Host')!=[PUBLIC_HOST]
                    or (not posted and self.headers.get('Content-Length','') not in ('','0'))
                    or set(names).intersection({'authorization','transfer-encoding','expect','trailer',
                                                  'upgrade','content-encoding','range'})
                    or (not private and AUTH.lower() in names)):
                return None
            env={'PATH_INFO':path,'REQUEST_METHOD':method,'wsgi.url_scheme':'https',
                 'HTTP_HOST':PUBLIC_HOST,'QUERY_STRING':query}
            for field in ('Cookie','Origin') + ((AUTH,) if private else ()):
                if field in self.headers:
                    env['HTTP_'+field.upper().replace('-','_')]=self.headers[field]
            if posted:
                n=self.headers.get('Content-Length','')
                if self.headers.get('Content-Type')!=FORM or not re.fullmatch('[1-9][0-9]{0,3}',n) or int(n)>MAX_FORM:
                    return None
                env.update(CONTENT_LENGTH=n, CONTENT_TYPE=FORM)
            return env

        def _identity(self):
            env=self._parse_identity()
            if env is None:
                return self.reply(400)
            if clock()>=deadline:
                return self.reply(503)
            result=[]
            def capture(status,headers):
                result.append((int(status[:3]),headers))
            try:
                if env.get('CONTENT_LENGTH'):
                    n=int(env['CONTENT_LENGTH'])
                    buffer=bytearray()
                    stop=time.monotonic()+3
                    while len(buffer)<n:
                        budget=stop-time.monotonic()
                        if budget<=0:
                            return self.reply(400)
                        self.request.settimeout(budget)
                        part=self.rfile.read1(n-len(buffer))
                        if not part:
                            return self.reply(400)
                        buffer.extend(part)
                    env['wsgi.input']=io.BytesIO(buffer)
                body=b''.join(app(env,capture))
                if len(result)!=1 or body:
                    raise ValueError()
                status,headers=result[0]
                if clock()>=deadline:
                    return self.reply(503)
                selected=[(k,v) for k,v in headers if k in ('Location','Set-Cookie')]
                self.send_response_only(status,HTTPStatus(status).phrase)
                for k,v in selected:
                    self.send_header(k,v)
                self.send_header('Cache-Control','no-store')
                self.send_header('Referrer-Policy','no-referrer')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Length','0')
                self.send_header('Connection','close')
                self.end_headers()
                self.close_connection=True
            except (OSError,ValueError):
                self.close_connection=True

        def do_GET(self):
            if self.path.partition('?')[0] in METHODS:
                return self._identity()
            if not private:
                return super().do_GET()
            return self.reply(404)

        def do_HEAD(self):
            if not private and self.path=='/healthz':
                return super().do_GET()
            return self.reply(404)

        def do_POST(self):
            if self.path.partition('?')[0] in METHODS:
                return self._identity()
            if not private and self.path==ROUTE:
                return super().do_POST()  # Existing disabled Stripe handoff, no network.
            return self.reply(404)
    return Pilot


class PrivateTLS(QuietServer):
    def __init__(self,address,request_handler,tls):
        self.tls=tls
        super().__init__(address,request_handler)
    def get_request(self):
        sock,address=super().get_request()
        try:
            sock.settimeout(3)
            return self.tls.wrap_socket(sock,server_side=True),address
        except OSError:
            sock.close()
            raise


def run_public(env=os.environ):
    verify_env(env)
    deadline=lease(env.get(EXPIRY))
    if any('STRIPE' in k and v for k,v in env.items()):
        raise ValueError('Stripe credentials forbidden')
    ca=(ROOT/'aevrix-google-sandbox-relay.pem').read_text()
    app=IdentityEdge(grant=env.get(GRANT),certificate=ca,form_post=True)
    with QuietServer(('0.0.0.0',int(env['PORT'])), mount(app,deadline=deadline,form_post=True)) as srv:
        # Serving health after expiry prevents a Render restart rearming the pilot.
        srv.serve_forever()


def run_private(env=os.environ):
    if env.get('RENDER_SERVICE_ID')!=PRIVATE_ID:
        raise ValueError('wrong private service')
    deadline=lease(env.get(EXPIRY))
    app=protect_private(from_sandbox_environment(env,form_post=True),env.get(GRANT),form_post=True)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(ROOT/'aevrix-google-sandbox-relay.pem',ROOT/'aevrix-google-sandbox-relay.key')
    with PrivateTLS(('0.0.0.0',PRIVATE_PORT),mount(app,deadline=deadline,private=True,form_post=True),ctx) as srv:
        srv.timeout=.5
        while time.time()<deadline:
            srv.handle_request()
