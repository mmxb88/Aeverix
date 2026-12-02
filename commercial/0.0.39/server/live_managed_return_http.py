"""Unmounted, private signer-side browser return. Never infer payment from a redirect."""
import json
import threading
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .gateway import Budget, Gateway
from .live_managed_fulfilment import ManagedFulfilment
from .live_oidc_http import SESSION, _cookies
from .live_webhooks import valid

COMPLETE = "/v1/managed/license"


class ManagedReturnHttp:
    def __init__(self, *, public_origin, fulfilment, enabled=False):
        if type(fulfilment) is not ManagedFulfilment or type(enabled) is not bool:
            raise ValueError("exact private Managed fulfilment worker required")
        self._origin = origin(public_origin)
        self._host = urlsplit(self._origin).netloc
        self._worker = fulfilment
        self._enabled = enabled
        self._budget = Budget()
        self._slots = threading.BoundedSemaphore(2)

    def __call__(self, env, start):
        def reply(status, **kw):
            return Gateway.reply(start, status, **kw)
        if not self._enabled or env.get("PATH_INFO") != COMPLETE:
            return reply(404)
        if env.get("REQUEST_METHOD") != "POST":
            return reply(405, extra=(("Allow", "POST"),))
        if (env.get("wsgi.url_scheme") != "https" or env.get("HTTP_HOST") != self._host
                or env.get("QUERY_STRING") or env.get("SCRIPT_NAME")
                or env.get("CONTENT_LENGTH", "") not in ("", "0")
                or any(k in env for k in ("HTTP_AUTHORIZATION", "HTTP_TRANSFER_ENCODING",
                                          "HTTP_CONTENT_LENGTH", "HTTP_CONTENT_TYPE",
                                          "HTTP_CONTENT_ENCODING", "HTTP_RANGE"))):
            return reply(400)
        if (env.get("HTTP_ORIGIN") != self._origin
                or env.get("HTTP_SEC_FETCH_SITE") not in (None, "same-origin")):
            return reply(403)
        if not self._budget.admit():
            return reply(429)
        try:
            token = _cookies(env.get("HTTP_COOKIE", "")).get(SESSION)
            buyer = self._worker._sessions.resolve(token)
        except Denied:
            return reply(401)
        if not self._budget.admit(buyer.principal):
            return reply(429)
        if not self._slots.acquire(blocking=False):
            return reply(503)
        try:
            bundle = self._worker.complete_initial(token)
            if self._worker._sessions.resolve(token) != buyer:
                raise Denied()
            license_token = bundle.get("license")
            if not valid(license_token, r"[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}"):
                return reply(503)
            body = json.dumps({"license": license_token, "trust": bundle["trust"]},
                              separators=(",", ":"), sort_keys=True).encode("ascii")
            return reply(200, body=body, kind="application/json")
        except Denied:
            return reply(403)
        finally:
            self._slots.release()
