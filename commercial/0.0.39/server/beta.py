"""Private loopback-only beta reconstruction. No live mode; private local test service."""
import base64, hashlib, hmac, json, re, time
from http.server import HTTPServer, BaseHTTPRequestHandler
from dataclasses import dataclass
from cryptography.hazmat.primitives import serialization
from license_guard import DOMAIN, verify, ref, LicenseError, decode_segment

@dataclass(frozen=True)
class Evidence:
    customer_id: str
    subscription_id: str
    invoice_id: str
    price_id: str
    live_mode: bool
    active: bool
    paid: bool
    complete: bool
    refunded: bool
    disputed: bool
    paid_from: int
    paid_through: int
    observed_at: int

class Denied(Exception): pass

def b64(data): return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')

class Beta:
    def __init__(self, key, price, bindings, lookup, archive, digest, clock=None, *, registry=None):
        if not ref(price,'price_') or not callable(lookup) or not 0<len(archive)<=16*1024*1024 or not hmac.compare_digest(hashlib.sha256(archive).hexdigest(),digest):
            raise ValueError('invalid beta configuration')
        if registry is None and not 1<=len(bindings)<=1000: raise ValueError('invalid bindings')
        if registry is not None and (bindings or not callable(getattr(registry,'auth',None))): raise ValueError('invalid registry')
        self.registry=registry
        seen_c=set(); seen_s=set(); self.bindings={}
        for token_hash,c,s in bindings:
            if not isinstance(token_hash,str) or not re.fullmatch('[0-9a-f]{64}',token_hash) or token_hash=='0'*64 or token_hash in self.bindings or c in seen_c or s in seen_s or not ref(c,'cus_') or not ref(s,'sub_'):
                raise ValueError('invalid bindings')
            self.bindings[token_hash]=(c,s);seen_c.add(c);seen_s.add(s)
        self.key=key; self.public=key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw).hex()
        self.price=price;self.lookup=lookup;self.archive=bytes(archive);self.digest=digest;self.clock=clock or (lambda:int(time.time()))
    def auth(self, token):
        if self.registry is not None: return self.registry.auth(token)
        try:
            if len(token)!=43 or len(decode_segment(token))!=32: raise Denied()
            return self.bindings[hashlib.sha256(token.encode('ascii')).hexdigest()]
        except (KeyError,ValueError,TypeError): raise Denied() from None
    def trust(self,c,s):
        return dict(public_key_hex=self.public,customer_id=c,subscription_id=s,price_id=self.price,live_mode=False)
    def entitled(self,c,s):
        # Trusted server-side adapter only. Never construct evidence from client data.
        e=self.lookup(c,s); now=self.clock()
        if not isinstance(e,Evidence) or (e.customer_id,e.subscription_id,e.price_id)!=(c,s,self.price) or not ref(e.invoice_id,'in_') or e.live_mode is not False or e.active is not True or e.paid is not True or e.complete is not True or e.refunded is not False or e.disputed is not False or any(type(x) is not int for x in (now,e.paid_from,e.paid_through,e.observed_at)) or not (0<e.paid_from<=now<e.paid_through<=2**63-1 and 0<=now-e.observed_at<=300):
            raise Denied()
        return now,e.paid_through
    def issue(self,c,s):
        now,end=self.entitled(c,s)
        payload=json.dumps(dict(customer_id=c,subscription_id=s,price_id=self.price,live_mode=False,issued_at=now,expires_at=min(end,now+86400)),separators=(',',':')).encode()
        return b64(payload)+'.'+b64(self.key.sign(DOMAIN+payload))
    def download(self,c,s,token):
        verify(token,self.trust(c,s),self.clock())
        self.entitled(c,s)  # Fresh server-side evidence even for unexpired licenses.
        verify(token,self.trust(c,s),self.clock())
        return self.archive

def make_server(beta,port=0):
    if getattr(beta.registry, 'audit', None) is not None:
        raise ValueError('audited registry requires the WSGI gateway')
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(3)
        def log_message(self,*args): pass
        def reply(self,status,body=b'',kind='text/plain',extra=()):
            self.send_response(status);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)))
            for k,v in extra:self.send_header(k,v)
            self.end_headers();self.wfile.write(body)
        def dispatch(self):
            if self.headers.get_all('Host') != [f'127.0.0.1:{self.server.server_port}'] or self.headers.get_all('Origin'):return self.reply(400)
            if self.path not in ('/healthz','/v1/license','/v1/download'):return self.reply(404)
            if self.command!=('POST' if self.path=='/v1/license' else 'GET'):return self.reply(405)
            if self.headers.get_all('Transfer-Encoding') or self.headers.get_all('Range') or self.headers.get_all('Content-Length') not in (None,['0']):return self.reply(400)
            if self.path=='/healthz':return self.reply(204)
            a=self.headers.get_all('Authorization') or []
            if len(a)!=1 or not a[0].startswith('Bearer '):return self.reply(401)
            try:c,s=beta.auth(a[0][7:])
            except Denied:return self.reply(401)
            except Exception:return self.reply(503)
            try:
                if self.path=='/v1/license':
                    body=json.dumps({'license':beta.issue(c,s)},separators=(',',':')).encode()
                    if beta.auth(a[0][7:]) != (c,s): raise Denied()
                    return self.reply(200,body,'application/json')
                l=self.headers.get_all('X-Aevrix-License') or []
                if len(l)!=1:return self.reply(401)
                body=beta.download(c,s,l[0])
                if beta.auth(a[0][7:]) != (c,s): raise Denied()
                return self.reply(200,body,'application/zip',[('Content-Disposition','attachment; filename="aevrix-professional-beta.zip"'),('X-Archive-SHA256',beta.digest)])
            except (Denied,LicenseError):return self.reply(403)
            except Exception:return self.reply(503)
        do_GET=do_POST=do_HEAD=do_PUT=do_DELETE=dispatch
    return HTTPServer(('127.0.0.1',port),Handler)
