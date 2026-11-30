"""Staged Live ingress routing with purchase explicitly disabled.

A trusted HTTPS/framing boundary must establish scheme and host; this is not
an HTTP listener or a proof that deployed credentials work. Never forward
caller-supplied scheme or origin as a transport assertion.
"""
from .gateway import Gateway
from .live_browser_delivery import BrowserDelivery
from .live_browser_checkout import BrowserCheckout
from .live_oidc_http import START, RETURN, STATUS, LOGOUT
from .live_webhook_http import LiveWebhookEndpoint, PATH as WEBHOOK

CHECKOUT = '/v1/live/checkout'
HEALTH = '/healthz'
_BROWSER = frozenset((START, RETURN, STATUS, LOGOUT, '/v1/live/license', '/v1/live/download'))


class ClosedCutover:
    """Route exact public paths; Checkout is closed unless explicitly composed."""
    def __init__(self, browser, webhook, *, checkout=None):
        if type(browser) is not BrowserDelivery or type(webhook) is not LiveWebhookEndpoint:
            raise ValueError('exact staged components required')
        if browser.host != webhook.host or browser.delivery.inbox is not webhook.inbox:
            raise ValueError('one origin and receipt inbox required')
        if checkout is not None and (type(checkout) is not BrowserCheckout
                                     or checkout.host != browser.host
                                     or checkout.sessions is not browser.signin.sessions
                                     or checkout.path != browser.delivery.checkout_path):
            raise ValueError('one origin and buyer session directory required')
        self.checkout = checkout
        self.host, self.browser, self.webhook = browser.host, browser, webhook

    def __call__(self, env, start):
        if (env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST') != self.host
                or env.get('SCRIPT_NAME') or env.get('QUERY_STRING')
                or any(h in env for h in ('HTTP_TRANSFER_ENCODING', 'HTTP_CONTENT_LENGTH',
                                          'HTTP_CONTENT_ENCODING', 'HTTP_CONTENT_TYPE'))):
            return Gateway.reply(start, 400)
        path, method = env.get('PATH_INFO'), env.get('REQUEST_METHOD')
        if path == WEBHOOK:
            return self.webhook(env, start)
        if path in _BROWSER:
            return self.browser(env, start)
        if path == CHECKOUT and self.checkout is not None:
            return self.checkout(env, start)
        if path in (CHECKOUT, HEALTH):
            if env.get('CONTENT_LENGTH', '') not in ('', '0'):
                return Gateway.reply(start, 400)
            expected = 'POST' if path == CHECKOUT else 'GET'
            if method != expected:
                return Gateway.reply(start, 405, extra=(('Allow', expected),))
            # Health is process liveness only, never an authority to enable sales.
            return Gateway.reply(start, 503 if path == CHECKOUT else 200)
        return Gateway.reply(start, 404)
