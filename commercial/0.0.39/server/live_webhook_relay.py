"""Carry exact Live Stripe bytes to the private receiver, with no sale route.

Both WSGI adapters require trusted framing before invocation. The public edge
never holds the Stripe signing key. The private receiver remains authoritative.
"""
import hashlib
import hmac
import http.client
import io
import ssl

from http import HTTPStatus
from .live_webhook_http import PATH, LiveWebhookEndpoint
from .live_webhooks import MAX_BODY, valid

PRIVATE_HOST = 'aevrix-sandbox-private-0vrm'
PRIVATE_PORT = 10044
AUTH = 'X-Aevrix-Live-Relay'
AUTH_ENV = 'HTTP_X_AEVRIX_LIVE_RELAY'


def _reply(start, status, extra=()):
    start(f'{status} {HTTPStatus(status).phrase}', [
        ('Content-Type', 'text/plain'), ('Content-Length', '0'),
        ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
        ('Referrer-Policy', 'no-referrer'), *extra])
    return [b'']


def _grant(value):
    if not valid(value, r'[A-Za-z0-9_-]{43}'):
        raise ValueError('independent webhook relay credential required')
    return value


def _payload(env, host):
    if (env.get('wsgi.url_scheme')!='https' or env.get('HTTP_HOST')!=host
            or env.get('SCRIPT_NAME') or env.get('QUERY_STRING')
            or any(k in env for k in ('HTTP_TRANSFER_ENCODING','HTTP_CONTENT_LENGTH',
                    'HTTP_CONTENT_ENCODING','HTTP_CONTENT_TYPE','HTTP_AUTHORIZATION',
                    'HTTP_COOKIE','HTTP_ORIGIN','HTTP_RANGE'))):
        raise ValueError('unexpected webhook framing')
    n, signature = env.get('CONTENT_LENGTH'), env.get('HTTP_STRIPE_SIGNATURE')
    if (not valid(env.get('CONTENT_TYPE'), r'(?i:application/json(?:; *charset=utf-8)?)')
            or not valid(n,r'[1-9][0-9]{0,5}') or int(n)>MAX_BODY
            or not valid(signature,r'[A-Za-z0-9_=,]{1,2048}')):
        raise ValueError('incomplete webhook')
    raw=env['wsgi.input'].read(int(n))
    if type(raw) is not bytes or len(raw)!=int(n):
        raise ValueError('incomplete webhook')
    return raw,signature


def wrap_private(receiver, grant):
    if type(receiver) is not LiveWebhookEndpoint:
        raise ValueError('exact Live webhook required')
    grant=_grant(grant)
    def app(env,start):
        presented=env.get(AUTH_ENV)
        if (not valid(presented,r'[A-Za-z0-9_-]{43}')
                or not hmac.compare_digest(presented,grant)):
            return _reply(start,403)
        copied=dict(env)
        copied.pop(AUTH_ENV)
        return receiver(copied,start)
    return app


class LiveWebhookRelay:
    def __init__(self, *, public_host, grant, certificate, certificate_sha256):
        if (not valid(public_host,r'[a-z0-9.\-]{1,253}')
                or not valid(certificate_sha256,r'[0-9a-f]{64}')
                or type(certificate) is not bytes or not 1<=len(certificate)<=16384
                or certificate.count(b'-----BEGIN CERTIFICATE-----')!=1
                or not hmac.compare_digest(hashlib.sha256(certificate).hexdigest(),certificate_sha256)):
            raise ValueError('exact HTTPS hostname and pinned private certificate required')
        self.host,self.grant=public_host,_grant(grant)
        self.ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        self.ctx.load_verify_locations(cadata=certificate.decode('ascii'))

    def _connect(self):
        return http.client.HTTPSConnection(PRIVATE_HOST,PRIVATE_PORT,timeout=4,context=self.ctx)

    def __call__(self, env, start):
        if env.get('PATH_INFO')!=PATH:
            return _reply(start,404)
        if env.get('REQUEST_METHOD')!='POST':
            return _reply(start,405,extra=(('Allow','POST'),))
        try:
            if AUTH_ENV in env:
                raise ValueError('relay credential is never supplied by a caller')
            raw,signature=_payload(env,self.host)
        except (KeyError, OSError, TypeError, ValueError):
            return _reply(start,400)
        conn=None
        try:
            conn=self._connect()
            conn.request('POST',PATH,body=raw,headers={'Host':self.host,AUTH:self.grant,
                'Connection':'close','Stripe-Signature':signature,'Content-Type':'application/json'})
            response=conn.getresponse()
            if (response.headers.get_all('Cache-Control')!=['no-store']
                    or response.headers.get_all('Location') is not None
                    or response.headers.get_all('Transfer-Encoding') is not None):
                return _reply(start,503)
            if response.status==204:
                if response.headers.get_all('Content-Length') is not None or response.read(1):
                    return _reply(start,503)
                start('204 No Content',[('Cache-Control','no-store'),('X-Content-Type-Options','nosniff')])
                return [b'']
            if response.status in (400,403,415) and response.headers.get_all('Content-Length')==['0']:
                return _reply(start,response.status)
            return _reply(start,503)
        except (OSError,http.client.HTTPException):
            return _reply(start,503)
        finally:
            if conn is not None:
                conn.close()
