"""Browser entry point for a pre-enrolled, explicitly admitted Live buyer."""
import sqlite3
import threading
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .checkout_binding import CheckoutBinding
from .gateway import Budget, Gateway
from .live_oidc_http import SESSION, _cookies
from .stripe_checkout import CheckoutUnavailable
from .stripe_live_create import StripeLiveCheckoutCreate, PRICE, PRODUCT


class BrowserCheckout:
    def __init__(self, *, public_origin, sessions, path, writer):
        self.origin = origin(public_origin)
        self.host = urlsplit(self.origin).netloc
        if type(writer) is not StripeLiveCheckoutCreate or writer._base != self.origin:
            raise ValueError("exact first-party Checkout writer required")
        self.sessions, self.path, self.writer = sessions, path, writer
        self.budget, self.slots = Budget(), threading.BoundedSemaphore(2)

    def __call__(self, env, start):
        def reply(code, **kw):
            return Gateway.reply(start, code, **kw)
        if (env.get("wsgi.url_scheme") != "https" or env.get("HTTP_HOST") != self.host
                or env.get("QUERY_STRING") or env.get("SCRIPT_NAME")
                or env.get("CONTENT_LENGTH", "") not in ("", "0")
                or any(k in env for k in ("HTTP_AUTHORIZATION", "HTTP_TRANSFER_ENCODING",
                                          "HTTP_CONTENT_LENGTH", "HTTP_CONTENT_TYPE"))):
            return reply(400)
        if env.get("REQUEST_METHOD") != "POST":
            return reply(405, extra=(("Allow", "POST"),))
        if (env.get("HTTP_ORIGIN") != self.origin
                or env.get("HTTP_SEC_FETCH_SITE") not in (None, "same-origin")):
            return reply(403)
        if not self.budget.admit():
            return reply(429)
        if not self.slots.acquire(blocking=False):
            return reply(503)
        try:
            token = _cookies(env.get("HTTP_COOKIE", "")).get(SESSION)
            buyer = self.sessions.resolve(token)
            if not self.budget.admit(buyer.principal):
                return reply(429)
            bind = CheckoutBinding(self.path, authenticate=lambda: self.sessions.resolve(token),
                                   price=PRICE, product=PRODUCT)
            url = bind.start(self.writer.create, resume=self.writer.resume)
            return reply(303, extra=(("Location", url),))
        except Denied:
            return reply(403)
        except (CheckoutUnavailable, OSError, ValueError, sqlite3.Error):
            return reply(503)
        finally:
            self.slots.release()
