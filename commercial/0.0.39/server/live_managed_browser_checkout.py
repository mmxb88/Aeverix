"""Unmounted Managed-only browser Checkout endpoint. Production pilot unchanged."""
import sqlite3
import secrets
import threading
from pathlib import Path
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .checkout_binding import CheckoutBinding, CreateIntent, TTL
from .gateway import Budget, Gateway
from .live_oidc_http import BuyerSessions, SESSION, _cookies
from .stripe_checkout import CheckoutUnavailable
from .live_webhooks import valid
from .stripe_live_create import PRICE, PRODUCT
from .stripe_managed_checkout_create import StripeManagedCheckoutCreate

PATH = "/v1/managed/checkout"


class ManagedBrowserCheckout:
    def __init__(self, *, public_origin, sessions, path, legacy_path, writer, enabled=False):
        self.origin = origin(public_origin)
        self.host = urlsplit(self.origin).netloc
        if (type(writer) is not StripeManagedCheckoutCreate or writer._base != self.origin
                or type(sessions) is not BuyerSessions or type(enabled) is not bool):
            raise ValueError("exact Managed writer and buyer session store required")
        self.sessions, self.path, self.writer = sessions, Path(path).absolute(), writer
        self.legacy_path, self.enabled = Path(legacy_path).absolute(), enabled
        if self.path.name != "managed-checkout.sqlite" or self.path == self.legacy_path:
            raise ValueError("separate Managed binding store required")
        self.budget, self.slots = Budget(), threading.BoundedSemaphore(2)

    def _renew_expired_unpaid(self, bind, buyer):
        # Never replace an uncertain issuance, a completed session, a paid
        # binding, or a different buyer's binding. Provider read is outside
        # the SQLite transaction; the complete snapshot is compared again.
        with bind._tx() as db:
            row = bind._row(db, buyer)
            now = bind._now()
        if row is None or type(row[3]) is not int or now < row[3]:
            return
        customer, nonce, created, expires, session, subscription, invoice = row
        if (not bind._valid_session(session) or subscription is not None or invoice is not None
                or not valid(nonce, r"[0-9a-f]{64}") or type(created) is not int or not 0 < created < expires):
            raise Denied()
        intent=CreateIntent(nonce,customer,*bind.policy,expires)
        if self.writer.expired_unpaid(session,intent,now=now) is not True:
            raise Denied()
        with bind._tx() as db:
            if bind._buyer()!=buyer or bind._row(db,buyer)!=row:
                raise Denied()
            now=bind._now()
            if now < expires:
                raise Denied()
            db.execute("UPDATE bindings SET nonce=?,created=?,expires=?,session=NULL WHERE principal=?",
                       (secrets.token_hex(32),now,now+TTL,buyer.principal))

    def __call__(self, env, start):
        def reply(code, **kw):
            return Gateway.reply(start, code, **kw)
        if self.enabled is not True or env.get("PATH_INFO") != PATH:
            return reply(404)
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
            if self.path.samefile(self.legacy_path):
                raise Denied()
            bind = CheckoutBinding(self.path, authenticate=lambda: self.sessions.resolve(token),
                                   price=PRICE, product=PRODUCT)
            self._renew_expired_unpaid(bind, buyer)
            url = bind.start(self.writer.create, resume=self.writer.resume)
            return reply(303, extra=(("Location", url),))
        except Denied:
            return reply(403)
        except (CheckoutUnavailable, OSError, ValueError, sqlite3.Error):
            return reply(503)
        finally:
            self.slots.release()
