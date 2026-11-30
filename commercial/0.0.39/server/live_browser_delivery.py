"""Compose signed browser sign-in with private Live delivery; no Checkout creation."""
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .gateway import Gateway
from .live_gateway import LiveGateway
from .live_oidc_http import SignInHttp, SESSION, START, RETURN, STATUS, LOGOUT, _cookies


class BrowserDelivery:
    """Use only behind trusted HTTPS ingress which rejects ambiguities before WSGI."""
    def __init__(self, *, external_origin, flow, sessions, source, paths, issuer, inbox,
                 checkout_get, items_get):
        if flow.form_post is not True:
            raise ValueError("POST-only identity callback required")
        self.origin = origin(external_origin)
        self.host = urlsplit(self.origin).netloc.lower()
        self.signin = SignInHttp(external_origin=self.origin, flow=flow, sessions=sessions)

        def resolve(token):
            try:
                return sessions.resolve(token)
            except Denied:
                return None

        self.delivery = LiveGateway(external_origin=self.origin, source=source, paths=paths,
            issuer=issuer, inbox=inbox, validate_bearer=resolve,
            checkout_get=checkout_get, items_get=items_get)

    def __call__(self, env, start):
        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST','').lower() != self.host:
            return Gateway.reply(start,400)
        path=env.get('PATH_INFO')
        if path in (START,RETURN,STATUS,LOGOUT):
            return self.signin(env,start)
        if path not in ('/v1/live/license','/v1/live/download'):
            return Gateway.reply(start,404)
        method='POST' if path.endswith('/license') else 'GET'
        if env.get('REQUEST_METHOD') != method:
            return Gateway.reply(start,405,extra=(('Allow',method),))
        if ('HTTP_AUTHORIZATION' in env or env.get('QUERY_STRING') or
                env.get('HTTP_SEC_FETCH_SITE') not in (None,'same-origin')):
            return Gateway.reply(start,400)
        inbound_origin=env.get('HTTP_ORIGIN')
        if inbound_origin not in ((self.origin,) if method=='POST' else (None,self.origin)):
            return Gateway.reply(start,403)
        try:
            token=_cookies(env.get('HTTP_COOKIE','')).get(SESSION)
        except Denied:
            return Gateway.reply(start,401)
        if not token:
            return Gateway.reply(start,401)
        # Credential stays in-process. The core gateway revalidates it against the
        # same short-lived session and buyer directory before releasing any output.
        inner=dict(env)
        del inner['HTTP_COOKIE']
        inner.pop('HTTP_ORIGIN',None)
        inner['HTTP_AUTHORIZATION']='Bearer '+token
        return self.delivery(inner,start)
