"""Explicit Render-managed public edge for one Sandbox Checkout only."""
from contextlib import contextmanager
import http.client
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import re
import ssl
import time

from .webhooks import MAX_BODY, Rejected, authenticate

SERVICE='srv-dc6deal6e07s73dk4lhg'
PUBLIC='aevrix-webhook-sandbox-preflight.onrender.com'
PRIVATE='aevrix-sandbox-private-0vrm'
PRIVATE_PORT=10041
ROUTE='/v1/stripe/sandbox/checkout-handoff'
PRIVATE_ROUTE='/v1/private/sandbox-receipt'
SAFE_STATUS={204,400,401,403,404,405,429,503}


def verify_env(env):
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='web'
            or env.get('RENDER_SERVICE_ID')!=SERVICE
            or env.get('RENDER_EXTERNAL_HOSTNAME')!=PUBLIC
            or env.get('RENDER_EXTERNAL_URL')!='https://'+PUBLIC):
        raise ValueError('exact isolated Render edge required')


@contextmanager
def configured(env, *, secret_file='/etc/secrets/aevrix-sandbox-relay-ca.pem'):
    """Explicit managed-ingress deployment guard; never infer HTTPS from a header."""
    verify_env(env)
    fields=('AEVRIX_EDGE_SESSION','AEVRIX_EDGE_SIGNING_SECRET','AEVRIX_EDGE_GRANT')
    enabled=env.get('AEVRIX_EDGE_ENABLE')
    if enabled is None and not any(env.get(k) for k in fields):
        yield None
        return
    if enabled!='1' or not all(env.get(k) for k in fields):
        raise ValueError('incomplete Sandbox binding')
    from hashlib import sha256
    with open(secret_file,'rb') as f:
        pem=f.read(65537)
    pin=env.get('AEVRIX_EDGE_CA_SHA256','')
    if len(pem)>65536 or not re.fullmatch('[a-f0-9]{64}',pin) or sha256(pem).hexdigest()!=pin:
        raise ValueError('invalid pinned private CA')
    if pem.count(b'-----BEGIN CERTIFICATE-----')!=1:
        raise ValueError('single pinned private certificate required')
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cadata=pem.decode('ascii'))
    session,secret,grant=[env[k] for k in fields]
    if (not re.fullmatch('cs_test_[A-Za-z0-9]{1,120}',session)
            or not re.fullmatch('whsec_[A-Za-z0-9_]{16,200}',secret)
            or not re.fullmatch('[A-Za-z0-9_-]{43}',grant)):
        raise ValueError('malformed Sandbox grant')
    yield capture(session,secret,grant,ctx)


def capture(session, secret, grant, ctx, clock=time.time):
    def send(env):
        raw=env['wsgi.input'].read()
        sig=env['HTTP_STRIPE_SIGNATURE']
        try:
            event=authenticate(raw,sig,secret,int(clock()))
        except Rejected:
            return 403
        if event is None or event[1:]!=('checkout.session.completed',session):
            return 403
        conn=http.client.HTTPSConnection(PRIVATE,PRIVATE_PORT,timeout=4,context=ctx)
        try:
            conn.request('POST',PRIVATE_ROUTE,body=raw,headers={'Connection':'close',
                'Content-Type':'application/json','Stripe-Signature':sig,'Authorization':'Bearer '+grant})
            reply=conn.getresponse()
            if reply.status==204 and reply.headers.get_all('Cache-Control')==['no-store'] and not reply.read(1):
                return 204
            return 503
        except (OSError,http.client.HTTPException):
            return 503
        finally:
            conn.close()
    return send


def handler(app, host=PUBLIC, *, route=ROUTE, extra_forbidden=(), label="SANDBOX"):
    class Edge(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.0'
        server_version='AEVRIXSandbox'
        sys_version=''
        def setup(self):
            self.request.settimeout(4)
            super().setup()
        def log_message(self,*_):
            pass
        def send_error(self,code,*_):
            self.reply(400 if code not in SAFE_STATUS else code)
        def reply(self,code,body=b''):
            self.send_response_only(code,HTTPStatus(code).phrase)
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            if code!=204:
                self.send_header('Content-Length',str(len(body)))
            self.send_header('Connection','close')
            self.end_headers()
            self.close_connection=True
            if body and self.command!='HEAD':
                self.wfile.write(body)
        def valid_metadata(self):
            rows=list(self.headers.raw_items())
            names=[k.lower() for k,_ in rows]
            if (len(names)>40 or len(set(names))!=len(names)
                    or sum(len(k)+len(v) for k,v in rows)>8192
                    or any(not re.fullmatch(r'[\x20-\x7e]*',v) for _,v in rows)):
                return 'header-shape'
            if self.headers.get_all('Host')!=[host]:
                return 'host'
            if set(names).intersection({'transfer-encoding','content-encoding','expect',
                'trailer','upgrade','authorization','cookie','origin','range','x-aevrix-edge-proof',
                *extra_forbidden}):
                return 'unsupported-header'
            return None
        def do_GET(self):
            if self.path!='/healthz':
                return self.reply(404)
            return self.reply(200,b'{"status":"ok","scope":"sandbox-only"}')
        do_HEAD=do_GET
        def do_POST(self):
            # Verify the original target before Python's normalization.
            if self.raw_requestline not in (b'POST '+route.encode()+b' HTTP/1.1\r\n',
                                           b'POST '+route.encode()+b' HTTP/1.0\r\n'):
                return self.reply(404)
            if app is None:
                return self.reply(503)
            length=self.headers.get('Content-Length','')
            signature=self.headers.get('Stripe-Signature','')
            issue=self.valid_metadata()
            if issue is None and not re.fullmatch(r'application/json(?:; *charset=utf-8)?',
                                                   self.headers.get('Content-Type',''),re.I):
                issue='media-type'
            if issue is None and (not re.fullmatch(r'[1-9][0-9]{0,5}',length) or int(length)>MAX_BODY):
                issue='length'
            if issue is None and not re.fullmatch(r'[A-Za-z0-9=,]{1,2048}',signature):
                issue='signature-format'
            if issue is not None:
                print('AEVRIX_'+label+'_EDGE_REJECT '+issue,flush=True)
                return self.reply(400)
            try:
                end=time.monotonic()+4
                body=bytearray()
                while len(body)<int(length):
                    remaining=end-time.monotonic()
                    if remaining<=0:
                        return self.reply(503)
                    self.request.settimeout(remaining)
                    part=self.rfile.read1(min(16384,int(length)-len(body)))
                    if not part:
                        return self.reply(400)
                    body.extend(part)
                env={'PATH_INFO':route,'REQUEST_METHOD':'POST','wsgi.url_scheme':'https',
                   'HTTP_HOST':host,'CONTENT_LENGTH':length,'CONTENT_TYPE':'application/json',
                   'HTTP_STRIPE_SIGNATURE':signature,'QUERY_STRING':'','wsgi.input':io.BytesIO(body)}
                # Only this explicit platform adapter supplies the scheme. Nothing
                # from Forwarded/X-Forwarded-* enters the application.
                result=app(env)
                status=result if result in SAFE_STATUS else 503
                print('AEVRIX_'+label+'_EDGE_RESULT '+str(status),flush=True)
                return self.reply(status)
            except (TimeoutError,OSError):
                self.close_connection=True
            except Exception:
                return self.reply(503)
    return Edge


class QuietServer(HTTPServer):
    def handle_error(self,*_):
        pass


def main():
    with configured(os.environ) as app:
        print(json.dumps({'scope':'render-sandbox-edge','armed':app is not None,'live':False}),flush=True)
        with QuietServer(('0.0.0.0',int(os.environ['PORT'])),handler(app)) as srv:
            srv.serve_forever()


if __name__=='__main__':
    main()
