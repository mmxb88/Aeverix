"""Production Google identity bridge, with no payment or entitlement routes."""
import base64
import hashlib
import hmac
import http.client
import io
import re
import ssl
import time
from http import HTTPStatus
from http.server import HTTPServer

from .sandbox_render_edge import handler
from urllib.parse import urlsplit

from .live_webhook_relay import _grant as webhook_grant, _reply
from . import live_delivery_response as delivery_wire
from . import live_delivery_ui as delivery_ui


class Gateway:
    reply = staticmethod(_reply)

ISSUER = "https://accounts.google.com"
AUTHORIZE = ISSUER + "/o/oauth2/v2/auth"
EDGE = "https://aevrix-billing.onrender.com"
COOKIE, SESSION = "__Host-aevrix-login", "__Host-aevrix-session"
START, RETURN = "/v1/signin", "/v1/signin/callback"
STATUS, LOGOUT = "/v1/signin/session", "/v1/signin/logout"
FORM, MAX_FORM = "application/x-www-form-urlencoded", 4096
from .live_webhooks import valid

PUBLIC_HOST = urlsplit(EDGE).netloc
PRIVATE_HOST = 'aevrix-sandbox-private-0vrm'
PRIVATE_PORT = 10045
AUTH = 'X-Aevrix-Production-Identity'
AUTH_ENV = 'HTTP_X_AEVRIX_PRODUCTION_IDENTITY'
CHECKOUT = "/v1/live/checkout"
MANAGED_CHECKOUT = "/v1/managed/checkout"
MANAGED_LICENSE = "/v1/managed/license"
MANAGED_DOWNLOAD = "/v1/managed/download"
MANAGED_WIRE = {MANAGED_LICENSE: delivery_wire.LICENSE, MANAGED_DOWNLOAD: delivery_wire.DOWNLOAD}
MANAGED_READY = "X-Aevrix-Managed-Ready"
MANAGED_METHODS = {MANAGED_CHECKOUT: "POST", MANAGED_LICENSE: "POST", MANAGED_DOWNLOAD: "GET"}
MANAGED_DELIVERY_SCRIPT = (delivery_ui.SCRIPT.replace(b'/v1/live/', b'/v1/managed/')
    .replace(b'const {license} = await licenseReply.json();',b'const {license, trust} = await licenseReply.json();')
    .replace(b'      status.textContent = "Archive verifiee.',b'      if (!trust || trust.live_mode !== true) throw Error();\n'
        b'      save(new Blob([JSON.stringify(trust)+"\\n"],{type:"application/json"}),"aevrix-professional-trust.json");\n'
        b'      status.textContent = "Archive verifiee.'))
MANAGED_DELIVERY_HASH = base64.b64encode(hashlib.sha256(MANAGED_DELIVERY_SCRIPT).digest()).decode('ascii')
MANAGED_DELIVERY_HTML = delivery_ui.HTML.replace(delivery_ui.SCRIPT, MANAGED_DELIVERY_SCRIPT)
METHODS = {START:'GET', RETURN:'GET', STATUS:'GET', LOGOUT:'POST'}
STATUSES = {200,303,400,401,403,404,405,429,503}

# Fixed inline code runs only on the authenticated operator-pilot page.
_PILOT_SUBMIT_JS = b'''(() => {
  const form = document.getElementById("pilot-checkout");
  const button = form.querySelector("button");
  const status = document.getElementById("pilot-status");
  let pending = false;
  form.addEventListener("submit", (event) => {
    if (pending) { event.preventDefault(); return; }
    pending = true;
    button.disabled = true;
    status.textContent = "Ouverture de Stripe en cours. Merci de patienter.";
  });
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    pending = false;
    button.disabled = false;
    status.textContent = "";
  });
})();'''
_PILOT_SCRIPT_HASH = base64.b64encode(hashlib.sha256(_PILOT_SUBMIT_JS).digest()).decode("ascii")



def _grant(value):
    if not valid(value,r'[A-Za-z0-9_-]{43}'):
        raise ValueError('independent relay grant required')
    return value


def identity_grant(secret):
    material=hmac.new(webhook_grant(secret).encode("ascii"),b"aevrix.production.identity.relay.v1",hashlib.sha256).digest()
    return base64.urlsafe_b64encode(material).decode("ascii").rstrip("=")


def _methods(checkout, delivery=False, managed=False):
    if managed:
        if checkout or delivery:
            raise ValueError('Managed and legacy pilot modes are exclusive')
        return METHODS | MANAGED_METHODS
    return METHODS | ({CHECKOUT:"POST"} if checkout else {}) | (delivery_wire.PATHS if delivery else {})


def _request(env, *, form_post=False, checkout=False, delivery=False, managed=False):
    methods=_methods(checkout,delivery,managed)
    p=env.get('PATH_INFO')
    posted=form_post and p==RETURN
    length=env.get('CONTENT_LENGTH','')
    if (env.get('wsgi.url_scheme')!='https' or env.get('HTTP_HOST')!=PUBLIC_HOST
            or env.get('SCRIPT_NAME') or (not posted and length not in ('','0'))
            or any(k in env for k in ('HTTP_AUTHORIZATION','HTTP_TRANSFER_ENCODING',
                                      'HTTP_CONTENT_LENGTH','HTTP_RANGE'))):
        return None
    if p not in methods or env.get('REQUEST_METHOD')!=('POST' if posted else methods[p]):
        return None
    query, cookies, origin = (env.get('QUERY_STRING',''),env.get('HTTP_COOKIE',''),
                              env.get('HTTP_ORIGIN',''))
    if (not valid(query,r'[\x21-\x7e]{0,4096}') or ('#' in query) or (query and p!=RETURN)
            or not valid(cookies,r'[\x20-\x7e]{0,4096}')
            or origin not in (('', 'null', ISSUER) if posted else ('', EDGE)) or (p in (LOGOUT,CHECKOUT,delivery_wire.LICENSE,MANAGED_CHECKOUT,MANAGED_LICENSE) and origin!=EDGE) or (posted and query)):
        return None
    if p in MANAGED_METHODS and env.get('HTTP_SEC_FETCH_SITE') not in (None,'same-origin'):
        return None
    token=env.get('HTTP_X_AEVRIX_LICENSE')
    if token is not None and (p not in (delivery_wire.DOWNLOAD,MANAGED_DOWNLOAD) or not valid(token,r'[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}')):
        return None
    if not posted:
        return p,query,cookies,origin,b''
    if env.get('CONTENT_TYPE')!=FORM or not valid(length,r'[1-9][0-9]{0,3}') or int(length)>MAX_FORM:
        return None
    data=env['wsgi.input'].read(int(length))
    if len(data)!=int(length):
        return None
    return p,query,cookies,origin,data


def protect_private(app, grant, *, form_post=False, checkout=False, delivery=False, managed=False):
    grant = _grant(grant)
    def protected(env, start):
        presented=env.get(AUTH_ENV)
        if (not valid(presented,r'[A-Za-z0-9_-]{43}')
                or not hmac.compare_digest(grant,presented)):
            return Gateway.reply(start,403)
        parsed=_request(env,form_post=form_post,checkout=checkout,delivery=delivery,managed=managed)
        if parsed is None:
            return Gateway.reply(start,403)
        env=dict(env)
        env.pop(AUTH_ENV)
        if parsed[4]:
            env['wsgi.input']=io.BytesIO(parsed[4])
        return app(env,start)
    return protected


def pinned_context(pem):
    if type(pem) is not str or not 1<=len(pem)<=16384 or pem.count('-----BEGIN CERTIFICATE-----')!=1:
        raise ValueError('one explicitly trusted private certificate required')
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_verify_locations(cadata=pem)
    return ctx


def _cookies_are_expected(values, form_post):
    names=set()
    for v in values:
        site='None' if form_post and v.startswith(COOKIE+'=') else 'Lax'
        prefix, sep, age=v.partition(f'; Path=/; Secure; HttpOnly; SameSite={site}; Max-Age=')
        name, equal, data = prefix.partition('=')
        if (not sep or not equal or name in names or name not in (COOKIE,SESSION)
                or (not data and age!='0')
                or (data and (not valid(data,r'[A-Za-z0-9_-]{43}')
                              or age!=('300' if name==COOKIE else '600')))):
            return False
        names.add(name)
    return len(names)<=2


def _filtered(path, r, form_post=False, checkout=False, managed=False):
    if (r.status not in STATUSES or r.headers.get_all('Transfer-Encoding') or r.headers.get_all('Cache-Control')!=['no-store']
            or r.headers.get_all('Content-Length')!=['0'] or r.read(1)):
        raise ValueError()
    if managed and path==STATUS and r.status==200 and r.headers.get_all(MANAGED_READY)!=['1']:
        raise ValueError('private Managed status unavailable')
    location=r.headers.get_all('Location',[])
    cookies=r.headers.get_all('Set-Cookie',[])
    if r.status==303:
        if len(location)!=1:
            raise ValueError()
        link=location[0]
        if path==START and valid(link,r'[\x21-\x7e]{1,8192}') and link.startswith(AUTHORIZE+'?') and '#' not in link:
            expected={COOKIE}
        elif path==RETURN and link==STATUS:
            expected={COOKIE,SESSION}
        elif ((checkout and path==CHECKOUT) or (managed and path==MANAGED_CHECKOUT)) and valid(link,
                r'https://checkout\.stripe\.com/(?:c|g)/pay/cs_live_[A-Za-z0-9]{1,120}#[A-Za-z0-9._~%+\-]{1,4096}'):
            expected=set()
        else:
            raise ValueError()
    else:
        expected={SESSION} if path==LOGOUT and r.status==200 else set()
        if location:
            raise ValueError()
    if (not _cookies_are_expected(cookies, form_post)
            or {v.split('=',1)[0] for v in cookies}!=expected
            or (path==RETURN and r.status==303 and not any(v.startswith(COOKIE+'=;') for v in cookies))
            or (path==LOGOUT and cookies and not cookies[0].startswith(SESSION+'=;'))):
        raise ValueError()
    return tuple([('Location',x) for x in location]+[('Set-Cookie',x) for x in cookies])


class IdentityEdge:
    """Edge-to-private HTTPS only. No caller-supplied destination or credentials."""
    def __init__(self, *, grant, certificate, form_post=False, checkout=False, delivery=False, managed=False):
        self.checkout=checkout
        self.methods=_methods(checkout,delivery,managed)
        self.managed=managed
        self.pin=hashlib.sha256(ssl.PEM_cert_to_DER_cert(certificate)).digest() if managed else None
        self.delivery=delivery
        self.form_post=form_post
        self.grant=_grant(grant)
        self.ctx=pinned_context(certificate)

    def _socket(self):
        return http.client.HTTPSConnection(PRIVATE_HOST,PRIVATE_PORT,timeout=12 if self.managed else 4,context=self.ctx)

    def __call__(self, env, start):
        if env.get('PATH_INFO') not in self.methods:
            return Gateway.reply(start,404)
        item=_request(env,form_post=self.form_post,checkout=self.checkout,delivery=self.delivery,managed=self.managed)
        if item is None or AUTH_ENV in env:
            return Gateway.reply(start,400)
        path,query,cookies,origin,body=item
        headers={'Host':PUBLIC_HOST,AUTH:self.grant,'Connection':'close'}
        if cookies:
            headers['Cookie']=cookies
        if origin:
            headers['Origin']=origin
        if path in (delivery_wire.DOWNLOAD,MANAGED_DOWNLOAD) and 'HTTP_X_AEVRIX_LICENSE' in env:
            headers[delivery_wire.LICENSE_HEADER]=env['HTTP_X_AEVRIX_LICENSE']
        if path in MANAGED_METHODS and 'HTTP_SEC_FETCH_SITE' in env:
            headers['Sec-Fetch-Site']=env['HTTP_SEC_FETCH_SITE']
        con=self._socket()
        try:
            if self.managed:
                con.connect()
                peer=con.sock.getpeercert(binary_form=True)
                if not peer or not hmac.compare_digest(hashlib.sha256(peer).digest(),self.pin):
                    return Gateway.reply(start,503)
            if body:
                headers['Content-Type']=FORM
            con.request('POST' if body else self.methods[path],path+('?' + query if query else ''),
                        headers=headers,body=body if body else None)
            r=con.getresponse()
            wire=MANAGED_WIRE.get(path,path)
            if wire in delivery_wire.PATHS:
                fields,data=delivery_wire.validate(wire,r.status,r.getheaders(),r.read,managed=path in MANAGED_WIRE)
                return delivery_wire.reply(start,r.status,fields,data)
            return Gateway.reply(start,r.status,extra=_filtered(path,r,self.form_post,self.checkout,self.managed))
        except (ValueError,OSError,http.client.HTTPException):
            return Gateway.reply(start,503)
        finally:
            con.close()


def mount(app, *, base=None, private=False, checkout=False, delivery=False, managed=False, managed_hold=False):
    """Extend one existing edge, or handle identity alone on the private port."""
    if base is None:
        base = handler(None,host=PUBLIC_HOST)
    form_post=True
    methods=_methods(checkout,delivery,managed)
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
            if path not in methods or method!=('POST' if posted else methods[path]) or (sep and (posted or path!=RETURN)):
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
                    or 'x-aevrix-live-relay' in names
                    or (not private and AUTH.lower() in names)):
                return None
            env={'PATH_INFO':path,'REQUEST_METHOD':method,'wsgi.url_scheme':'https',
                 'HTTP_HOST':PUBLIC_HOST,'QUERY_STRING':query}
            for field in ('Cookie','Origin','Sec-Fetch-Site') + ((AUTH,) if private else ()):
                if field in self.headers:
                    env['HTTP_'+field.upper().replace('-','_')]=self.headers[field]
            if delivery_wire.LICENSE_HEADER in self.headers:
                if path not in (delivery_wire.DOWNLOAD,MANAGED_DOWNLOAD):
                    return None
                env['HTTP_X_AEVRIX_LICENSE']=self.headers[delivery_wire.LICENSE_HEADER]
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
                wire=MANAGED_WIRE.get(env['PATH_INFO'],env['PATH_INFO'])
                if wire in delivery_wire.PATHS:
                    cap=delivery_wire.LIMITS[wire]
                    buffer=bytearray()
                    for chunk in app(env,capture):
                        if type(chunk) is not bytes or len(chunk)>cap-len(buffer):
                            raise ValueError('oversized delivery response')
                        buffer.extend(chunk)
                    body=bytes(buffer)
                else:
                    body=b''.join(app(env,capture))
                if len(result)!=1:
                    raise ValueError()
                if wire in delivery_wire.PATHS:
                    status,headers=result[0]
                    fields,data=delivery_wire.validate(wire,status,headers,io.BytesIO(body).read,managed=env["PATH_INFO"] in MANAGED_WIRE)
                    self.send_response_only(status,HTTPStatus(status).phrase)
                    for k,v in fields:
                        self.send_header(k,v)
                    self.send_header('Connection','close')
                    self.end_headers()
                    self.close_connection=True
                    if data:
                        self.wfile.write(data)
                    return
                if body:
                    raise ValueError()
                status,headers=result[0]
                selected=[(k,v) for k,v in headers if k in ('Location','Set-Cookie')]
                if private and managed and env['PATH_INFO']==STATUS and status==200:
                    selected.append((MANAGED_READY,'1'))
                preview=(not private and env['PATH_INFO']==STATUS and status==200)
                page = (b'<!doctype html><html lang="fr"><meta charset="utf-8">'
                        b'<title>AEVRIX Professional</title><h1>Connexion Google confirm&eacute;e</h1>'
                        b'<p>Aper&ccedil;u de l&#39;espace client. Les ventes sont ferm&eacute;es.</p>'
                        b'<form method="post" action="/v1/signin/logout"><button>Se d&eacute;connecter</button></form></html>'
                        if preview else b'')
                if preview and checkout:
                    page=page.replace(b'<p>Aper&ccedil;u de l&#39;espace client. Les ventes sont ferm&eacute;es.</p>',
                        b'<p>Essai priv&eacute;, sans paiement.</p><form id="pilot-checkout" method="post" action="/v1/live/checkout"><button type="submit">Ouvrir le Checkout de v&eacute;rification</button></form>'
                        b'<p id="pilot-status" role="status" aria-live="polite"></p><script>'+_PILOT_SUBMIT_JS+b'</script>')
                if preview and managed and not managed_hold:
                    page=page.replace(b'<p>Aper&ccedil;u de l&#39;espace client. Les ventes sont ferm&eacute;es.</p>',
                        b'<p>Abonnement AEVRIX Professional : 19 $ US par mois, taxes applicables en sus.</p>'
                        b'<form id="pilot-checkout" method="post" action="/v1/managed/checkout"><button type="submit">S&#39;abonner via Stripe</button></form>'
                        b'<p id="pilot-status" role="status" aria-live="polite"></p><script>'+_PILOT_SUBMIT_JS+b'</script>')
                if preview and managed:
                    page=page.replace(b"</html>",MANAGED_DELIVERY_HTML+b"</html>")
                if preview and delivery:
                    page=page.replace(b"</html>",delivery_ui.HTML+b"</html>")
                self.send_response_only(status,HTTPStatus(status).phrase)
                if preview:
                    self.send_header('Content-Type','text/html; charset=utf-8')
                    # Browsers can apply form-action to the 303 destination too.
                    # The relay only ever emits a validated Stripe Checkout URL.
                    destination = " https://checkout.stripe.com" if checkout or managed else ""
                    policy = "default-src 'none'; form-action 'self'" + destination + "; frame-ancestors 'none'; base-uri 'none'"
                    scripts = ([_PILOT_SCRIPT_HASH] if checkout or managed else []) + ([delivery_ui.HASH] if delivery else []) + ([MANAGED_DELIVERY_HASH] if managed else [])
                    if scripts:
                        policy += "; script-src " + " ".join("'sha256-" + item + "'" for item in scripts)
                    if delivery or managed:
                        policy += "; connect-src 'self'"
                    self.send_header('Content-Security-Policy',policy)
                for k,v in selected:
                    self.send_header(k,v)
                self.send_header('Cache-Control','no-store')
                # Native POST forms send Origin: null under no-referrer.
                # Preserve exact-origin validation and do not leak cross-site referrers.
                self.send_header('Referrer-Policy','same-origin' if preview and (checkout or delivery or managed) else 'no-referrer')
                self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Length',str(len(page)))
                self.send_header('Connection','close')
                self.end_headers()
                if page:
                    self.wfile.write(page)
                self.close_connection=True
            except (ValueError,TypeError):
                if MANAGED_WIRE.get(env['PATH_INFO'],env['PATH_INFO']) in delivery_wire.PATHS:
                    return self.reply(503)
                self.close_connection=True
            except OSError:
                self.close_connection=True

        def do_GET(self):
            if self.path.partition('?')[0] in methods:
                return self._identity()
            if not private:
                return super().do_GET()
            return self.reply(404)

        def do_HEAD(self):
            if not private and self.path.partition('?')[0] not in methods:
                return super().do_HEAD()
            return self.reply(404)

        def do_POST(self):
            if managed_hold and self.path.partition('?')[0]==MANAGED_CHECKOUT:
                return self.reply(503)
            if self.path.partition('?')[0] in methods:
                return self._identity()
            if not private:
                return super().do_POST()
            return self.reply(404)
    return Pilot


class PrivateTLS(HTTPServer):
    request_queue_size=8

    def handle_error(self,*_):
        pass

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



def preview_app(env, *, pilot_identity=None):
    from .beta import Denied
    from .google_sandbox_login import GoogleKeyVerifier, TOKEN, PRIVATE_ID
    from .live_buyer_identity import VerifiedSubject
    from .live_oidc_exchange import OidcCodeExchange
    from .live_oidc_flow import LiveOidcFlow, _digest
    from .live_oidc_http import SignInHttp, SESSION_TTL, MAX_SESSIONS
    from secrets import token_urlsafe
    from threading import Lock

    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=PRIVATE_ID or env.get('AEVRIX_LIVE_ORIGIN')!=EDGE):
        raise ValueError('exact private Live identity service required')
    client=env.get('AEVRIX_LIVE_GOOGLE_CLIENT')
    if (not valid(client,r'[0-9]{6,20}-[a-z0-9]{16,64}\.apps\.googleusercontent\.com')
            or client==env.get('AEVRIX_LIVE_SANDBOX_GOOGLE_CLIENT')):
        raise ValueError('distinct Live Google client required')

    class Preview:
        issuer, audience=ISSUER,client
        def resolve(self, identity):
            if (type(identity) is not VerifiedSubject or (identity.issuer,identity.audience)!=(ISSUER,client)):
                raise Denied()
            if pilot_identity is not None:
                pilot_identity.pin(identity)
            # No Stripe customer or entitlement is created by the preview.
            return True

    class PreviewSessions:
        def __init__(self):
            self.rows,self.lock={},Lock()

        def issue(self, proof, previous=None):
            if proof is not True:
                raise Denied()
            token=token_urlsafe(32)
            key,now=_digest(token),time.monotonic()
            with self.lock:
                self.rows={k: end for k,end in self.rows.items() if end>now}
                if valid(previous,r'[A-Za-z0-9_-]{43}'):
                    self.rows.pop(_digest(previous),None)
                if len(self.rows)>=MAX_SESSIONS or key in self.rows:
                    raise Denied()
                self.rows[key]=now+SESSION_TTL
            return token

        def resolve(self, token):
            if not valid(token,r'[A-Za-z0-9_-]{43}'):
                raise Denied()
            key=_digest(token)
            with self.lock:
                if self.rows.get(key,0)<=time.monotonic():
                    self.rows.pop(key,None)
                    raise Denied()
            return True

        def drop(self, token):
            if valid(token,r'[A-Za-z0-9_-]{43}'):
                with self.lock:
                    self.rows.pop(_digest(token),None)

    redirect=EDGE+RETURN
    verifier=GoogleKeyVerifier(client,pilot_email=pilot_identity is not None)
    exchange=OidcCodeExchange(token_endpoint=TOKEN,client_id=client,
                              client_secret=env.get('AEVRIX_LIVE_GOOGLE_SECRET'),redirect_uri=redirect)
    flow=LiveOidcFlow(token_verifier=verifier,directory=Preview(),authorize_url=AUTHORIZE,
                    redirect_uri=redirect,exchange_code=exchange,form_post=True,pilot_email=pilot_identity is not None)
    return SignInHttp(external_origin=EDGE,flow=flow,sessions=PreviewSessions())


def _identity_only_pilot(env):
    # The webhook startup validates the separate production state. Fail only
    # this listener if the selected identity configuration is incomplete.
    from .live_render_runtime import STATE, seed
    from .live_buyer_identity import LiveBuyerDirectory
    from .live_customer_enrollment import CustomerEnrollment, PilotGoogleIdentity
    flag=env.get('AEVRIX_PRIVATE_PILOT_IDENTITY_ONLY')
    email=env.get('AEVRIX_PRIVATE_PILOT_GMAIL')
    if flag is None and email is None:
        return None
    if flag!='1' or not STATE.parent.is_mount():
        raise ValueError('explicit identity-only pilot and mounted state required')
    directory=LiveBuyerDirectory(STATE/'buyers.sqlite', issuer=ISSUER,
        audience=env['AEVRIX_LIVE_GOOGLE_CLIENT'],key=seed(env['AEVRIX_LIVE_BUYERS_KEY_HEX']))
    gate=PilotGoogleIdentity(directory,email)
    # Explicit opt-in, additive transaction; no change to receipts or entitlements.
    CustomerEnrollment(directory,permit=lambda _:False).initialize()
    gate.verify_schema()
    return gate


def private_identity_listener(env, address, tls, *, pilot_app=None):
    managed = getattr(pilot_app,'managed_identity',None)
    if managed is not None:
        if env.get('AEVRIX_LIVE_MANAGED')!='1' or env.get('AEVRIX_PRIVATE_PILOT_DELIVERY') is not None:
            raise ValueError('explicit exclusive Managed identity mode required')
        protected=protect_private(managed,identity_grant(env.get('AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT')),
                                  form_post=True,managed=True)
        return PrivateTLS((address,PRIVATE_PORT),mount(protected,private=True,managed=True),tls)
    pilot=pilot_app is not None and pilot_app.checkout is not None
    delivery=env.get('AEVRIX_PRIVATE_PILOT_DELIVERY')
    if delivery not in (None,'1') or (delivery=='1' and not pilot):
        raise ValueError('delivery requires the existing approved pilot buyer')
    delivery=delivery=='1'
    checkout=pilot and not delivery
    app=pilot_app if pilot else preview_app(env,pilot_identity=_identity_only_pilot(env))
    protected=protect_private(app,identity_grant(env.get('AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT')),
                              form_post=True,checkout=checkout,delivery=delivery)
    return PrivateTLS((address,PRIVATE_PORT),
                      mount(protected,private=True,checkout=checkout,delivery=delivery),tls)
