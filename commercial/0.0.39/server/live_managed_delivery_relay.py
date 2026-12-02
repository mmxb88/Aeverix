"""Unmounted Managed delivery relay. Private handlers remain authoritative."""
import hashlib
import hmac
import http.client
import ssl
import threading
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .gateway import Budget, Gateway
from .live_oidc_http import SESSION, _cookies
from .live_delivery_response import DOWNLOAD, LICENSE, reply, validate
from .live_managed_download_http import ManagedDownloadHttp, PATH
from .live_managed_return_http import COMPLETE, ManagedReturnHttp
from .live_google_identity import PRIVATE_HOST, PRIVATE_PORT
from .live_webhooks import valid

AUTH = "X-Aevrix-Production-Identity"
AUTH_ENV = "HTTP_X_AEVRIX_PRODUCTION_IDENTITY"
METHODS = {COMPLETE: "POST", PATH: "GET"}
FORMATS = {COMPLETE: LICENSE, PATH: DOWNLOAD}
TOKEN = r"[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}"


def _grant(value):
    if not valid(value, r"[A-Za-z0-9_-]{43}"):
        raise ValueError("dedicated Managed delivery grant required")
    return value


def private_delivery(*, completion, download, grant, enabled=False):
    grant = _grant(grant)
    if (type(completion) is not ManagedReturnHttp or type(download) is not ManagedDownloadHttp
            or completion._worker._sessions is not download._sessions
            or completion._origin != download._origin or type(enabled) is not bool):
        raise ValueError("both delivery handlers must share the trusted buyer session store")
    def app(env, start):
        path = env.get("PATH_INFO")
        if not enabled or path not in METHODS:
            return Gateway.reply(start, 404)
        presented = env.get(AUTH_ENV)
        if not valid(presented, r"[A-Za-z0-9_-]{43}") or not hmac.compare_digest(presented, grant):
            return Gateway.reply(start, 403)
        copied = dict(env)
        del copied[AUTH_ENV]
        return (completion if path == COMPLETE else download)(copied, start)
    return app


class ManagedDeliveryRelay:
    def __init__(self, *, public_origin, grant, certificate, certificate_sha256, enabled=False):
        self.origin = origin(public_origin)
        self.host = urlsplit(self.origin).netloc
        self.grant = _grant(grant)
        if (type(enabled) is not bool or type(certificate) is not bytes
                or not 1 <= len(certificate) <= 16384
                or certificate.count(b"-----BEGIN CERTIFICATE-----") != 1
                or not valid(certificate_sha256, r"[0-9a-f]{64}")
                or not hmac.compare_digest(hashlib.sha256(certificate).hexdigest(), certificate_sha256)):
            raise ValueError("pinned private TLS certificate required")
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        pem = certificate.decode("ascii")
        self.leaf_digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).digest()
        self.ctx.load_verify_locations(cadata=pem)
        self.enabled = enabled
        self.budget = Budget()
        self.slots = threading.BoundedSemaphore(2)

    def _connect(self):
        return http.client.HTTPSConnection(PRIVATE_HOST, PRIVATE_PORT, timeout=4, context=self.ctx)

    def __call__(self, env, start):
        path = env.get("PATH_INFO")
        if not self.enabled or path not in METHODS:
            return Gateway.reply(start, 404)
        method = METHODS[path]
        if env.get("REQUEST_METHOD") != method:
            return Gateway.reply(start, 405, extra=(("Allow", method),))
        if (env.get("HTTP_HOST") != self.host or env.get("wsgi.url_scheme") != "https"
                or env.get("SCRIPT_NAME") or env.get("QUERY_STRING")
                or env.get("CONTENT_LENGTH", "") not in ("", "0") or any(k in env for k in (
                    AUTH_ENV, "HTTP_AUTHORIZATION", "HTTP_RANGE", "HTTP_TRANSFER_ENCODING",
                    "HTTP_CONTENT_LENGTH", "HTTP_CONTENT_TYPE", "HTTP_CONTENT_ENCODING",
                    "CONTENT_TYPE", "HTTP_STRIPE_SIGNATURE"))):
            return Gateway.reply(start, 400)
        claimed_origin, site = env.get("HTTP_ORIGIN"), env.get("HTTP_SEC_FETCH_SITE")
        if (site not in (None, "same-origin") or claimed_origin not in (None, self.origin)
                or (path == COMPLETE and claimed_origin is None)):
            return Gateway.reply(start, 403)
        try:
            cookie = _cookies(env.get("HTTP_COOKIE", "")).get(SESSION)
        except Denied:
            return Gateway.reply(start, 401)
        token = env.get("HTTP_X_AEVRIX_LICENSE")
        if not valid(cookie, r"[A-Za-z0-9_-]{43}") or (path == PATH and not valid(token, TOKEN)):
            return Gateway.reply(start, 401)
        if path == COMPLETE and token is not None:
            return Gateway.reply(start, 400)
        headers = {"Host": self.host, "Cookie": f"{SESSION}={cookie}", AUTH: self.grant, "Connection": "close",
                   "Accept-Encoding": "identity"}
        if claimed_origin is not None:
            headers["Origin"] = self.origin
        if site is not None:
            headers["Sec-Fetch-Site"] = site
        if path == PATH:
            headers["X-Aevrix-License"] = token
        if not self.budget.admit() or not self.slots.acquire(blocking=False):
            return Gateway.reply(start, 429)
        conn = None
        try:
            conn = self._connect()
            conn.connect()
            peer = conn.sock.getpeercert(binary_form=True)
            if not peer or not hmac.compare_digest(hashlib.sha256(peer).digest(), self.leaf_digest):
                return Gateway.reply(start, 503)
            conn.request(method, path, headers=headers)
            response = conn.getresponse()
            fields, body = validate(FORMATS[path], response.status, response.getheaders(), response.read, managed=True)
            return reply(start, response.status, fields, body)
        except (OSError, ValueError, http.client.HTTPException):
            return Gateway.reply(start, 503)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except OSError:
                    pass
            self.slots.release()
