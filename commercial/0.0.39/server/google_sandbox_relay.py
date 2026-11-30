"""Identity-only Sandbox bridge. TLS ingress and certificate provisioning are external."""
import hmac
import http.client
import io
import ssl
from urllib.parse import urlsplit

from .gateway import Gateway
from .google_sandbox_login import AUTHORIZE, EDGE, ISSUER
from .live_oidc_flow import COOKIE
from .live_oidc_http import START, RETURN, STATUS, LOGOUT, SESSION, FORM, MAX_FORM
from .live_webhooks import valid

PUBLIC_HOST = urlsplit(EDGE).netloc
PRIVATE_HOST = 'aevrix-sandbox-private-0vrm'
PRIVATE_PORT = 10043
AUTH = 'X-Aevrix-Login-Relay'
METHODS = {START:'GET', RETURN:'GET', STATUS:'GET', LOGOUT:'POST'}
STATUSES = {200,303,400,401,403,404,405,429,503}


def _grant(value):
    if not valid(value,r'[A-Za-z0-9_-]{43}'):
        raise ValueError('independent relay grant required')
    return value


def _request(env, *, form_post=False):
    p=env.get('PATH_INFO')
    posted=form_post and p==RETURN
    length=env.get('CONTENT_LENGTH','')
    if (env.get('wsgi.url_scheme')!='https' or env.get('HTTP_HOST')!=PUBLIC_HOST
            or env.get('SCRIPT_NAME') or (not posted and length not in ('','0'))
            or any(k in env for k in ('HTTP_AUTHORIZATION','HTTP_TRANSFER_ENCODING',
                                      'HTTP_CONTENT_LENGTH','HTTP_RANGE'))):
        return None
    if p not in METHODS or env.get('REQUEST_METHOD')!=('POST' if posted else METHODS[p]):
        return None
    query, cookies, origin = (env.get('QUERY_STRING',''),env.get('HTTP_COOKIE',''),
                              env.get('HTTP_ORIGIN',''))
    if (not valid(query,r'[\x21-\x7e]{0,4096}') or ('#' in query) or (query and p!=RETURN)
            or not valid(cookies,r'[\x20-\x7e]{0,4096}')
            or origin not in (('', 'null', ISSUER) if posted else ('', EDGE)) or (p==LOGOUT and origin!=EDGE) or (posted and query)):
        return None
    if not posted:
        return p,query,cookies,origin,b''
    if env.get('CONTENT_TYPE')!=FORM or not valid(length,r'[1-9][0-9]{0,3}') or int(length)>MAX_FORM:
        return None
    data=env['wsgi.input'].read(int(length))
    if len(data)!=int(length):
        return None
    return p,query,cookies,origin,data


def protect_private(app, grant, *, form_post=False):
    grant = _grant(grant)
    def protected(env, start):
        presented=env.get('HTTP_X_AEVRIX_LOGIN_RELAY')
        if (not valid(presented,r'[A-Za-z0-9_-]{43}')
                or not hmac.compare_digest(grant,presented)):
            return Gateway.reply(start,403)
        parsed=_request(env,form_post=form_post)
        if parsed is None:
            return Gateway.reply(start,403)
        if parsed[4]:
            env=dict(env, **{'wsgi.input':io.BytesIO(parsed[4])})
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


def _filtered(path, r, form_post=False):
    if (r.status not in STATUSES or r.headers.get_all('Cache-Control')!=['no-store']
            or r.headers.get_all('Content-Length')!=['0'] or r.read(1)):
        raise ValueError()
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
    def __init__(self, *, grant, certificate, form_post=False):
        self.form_post=form_post
        self.grant=_grant(grant)
        self.ctx=pinned_context(certificate)

    def _socket(self):
        return http.client.HTTPSConnection(PRIVATE_HOST,PRIVATE_PORT,timeout=4,context=self.ctx)

    def __call__(self, env, start):
        if env.get('PATH_INFO') not in METHODS:
            return Gateway.reply(start,404)
        item=_request(env,form_post=self.form_post)
        if item is None or 'HTTP_X_AEVRIX_LOGIN_RELAY' in env:
            return Gateway.reply(start,400)
        path,query,cookies,origin,body=item
        headers={'Host':PUBLIC_HOST,AUTH:self.grant,'Connection':'close'}
        if cookies:
            headers['Cookie']=cookies
        if origin:
            headers['Origin']=origin
        con=self._socket()
        try:
            if body:
                headers['Content-Type']=FORM
            con.request('POST' if body else METHODS[path],path+('?' + query if query else ''),
                        headers=headers,body=body if body else None)
            r=con.getresponse()
            return Gateway.reply(start,r.status,extra=_filtered(path,r,self.form_post))
        except (ValueError,OSError,http.client.HTTPException):
            return Gateway.reply(start,503)
        finally:
            con.close()
