"""Unregistered WSGI route for an explicitly opted-in Managed archive.

Requires trusted TLS ingress enforcing raw-path/header/framing canonicality
and logging no request headers or query contents. This callable never logs
either credential and has no fallback to a standard or pilot handler.
"""
import threading
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .gateway import Budget, Gateway
from .live_delivery_response import reply
from .live_managed_archive import ManagedArchive
from .live_oidc_http import BuyerSessions, SESSION, _cookies
from .live_webhooks import valid

PATH = "/v1/managed/download"


class ManagedDownloadHttp:
    def __init__(self, *, external_origin, sessions, archive_for, enabled=False):
        if (type(enabled) is not bool or type(sessions) is not BuyerSessions
                or not callable(archive_for)):
            raise ValueError("trusted Managed download configuration required")
        self._enabled = enabled
        self._origin = origin(external_origin).lower()
        self._host = urlsplit(self._origin).netloc
        self._sessions = sessions
        # Factory opens existing stores with a per-request authenticator. It
        # must not create databases or accept any browser-facing configuration.
        self._archive_for = archive_for
        self._budget = Budget()
        self._slots = threading.BoundedSemaphore(2)

    def __call__(self, env, start):
        def refuse(status, extra=()):
            return Gateway.reply(start, status, extra=extra)
        if not self._enabled or env.get("PATH_INFO") != PATH:
            return refuse(404)
        host = env.get("HTTP_HOST")
        if (type(host) is not str or host.lower() != self._host
                or env.get("wsgi.url_scheme") != "https"):
            return refuse(400)
        if (env.get("SCRIPT_NAME") or env.get("QUERY_STRING")
                or env.get("CONTENT_LENGTH", "") not in ("", "0")
                or any(k in env for k in ("HTTP_TRANSFER_ENCODING", "HTTP_CONTENT_LENGTH",
                                           "HTTP_RANGE", "HTTP_AUTHORIZATION"))):
            return refuse(400)
        if env.get("REQUEST_METHOD") != "GET":
            return refuse(405, (("Allow", "GET"),))
        if (env.get("HTTP_ORIGIN") not in (None, self._origin)
                or env.get("HTTP_SEC_FETCH_SITE") not in (None, "same-origin")):
            return refuse(403)
        if not self._budget.admit():
            return refuse(429)
        token = env.get("HTTP_X_AEVRIX_LICENSE")
        if not valid(token, r"[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}"):
            return refuse(401)
        try:
            cookie = _cookies(env.get("HTTP_COOKIE", "")).get(SESSION)
            buyer = self._sessions.resolve(cookie)
        except Denied:
            return refuse(401)
        except Exception:
            return refuse(503)
        if not self._budget.admit(buyer.principal):
            return refuse(429)
        if not self._slots.acquire(blocking=False):
            return refuse(503)
        active = True
        try:
            def authenticate():
                if not active or self._sessions.resolve(cookie) != buyer:
                    raise Denied()
                return buyer
            archive = self._archive_for(authenticate=authenticate)
            if type(archive) is not ManagedArchive or archive._delivery._binding._buyer() != buyer:
                raise Denied()
            headers, body = archive.download(token)
            if authenticate() != buyer:
                raise Denied()
        except Denied:
            return refuse(403)
        except Exception:
            return refuse(503)
        finally:
            active = False
            self._slots.release()
        return reply(start, 200, headers, body)
