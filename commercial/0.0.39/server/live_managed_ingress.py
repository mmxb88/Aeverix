"""Staged private HTTP/1.1 boundary for exactly the three Managed browser routes.

No server startup/production wiring. The caller owns a pinned private TLS
listener, an absolute connection deadline, and close-after-response semantics.
"""
import io
import re

from .gateway import Gateway
from .live_managed_delivery_relay import AUTH_ENV, COMPLETE, PATH
from .live_managed_private_bundle import CHECKOUT

_METHOD = {CHECKOUT: "POST", COMPLETE: "POST", PATH: "GET"}
_HEADERS = {
    b"host": "HTTP_HOST",
    b"cookie": "HTTP_COOKIE",
    b"origin": "HTTP_ORIGIN",
    b"sec-fetch-site": "HTTP_SEC_FETCH_SITE",
    b"x-aevrix-managed-delivery-relay": AUTH_ENV,
    b"x-aevrix-license": "HTTP_X_AEVRIX_LICENSE",
    b"accept-encoding": None,
    b"connection": None,
    b"content-length": "CONTENT_LENGTH",
}
HEADER_MAX = 8192


class Refused(ValueError):
    def __init__(self, status):
        self.status = status


def browser_environ(raw, *, host):
    if (type(raw) is not bytes or len(raw) > HEADER_MAX or not raw.endswith(b"\r\n\r\n")
            or raw.count(b"\r\n\r\n") != 1):
        raise Refused(400)
    lines = raw[:-4].split(b"\r\n")
    if len(lines) < 2 or len(lines) > 1 + len(_HEADERS):
        raise Refused(400)
    try:
        method, path, version = lines[0].decode("ascii").split(" ")
    except (UnicodeError, ValueError):
        raise Refused(400) from None
    if version != "HTTP/1.1":
        raise Refused(400)
    if path not in _METHOD:
        raise Refused(404)
    if method != _METHOD[path]:
        raise Refused(405)
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "SERVER_PROTOCOL": version,
           "SCRIPT_NAME": "", "QUERY_STRING": "", "CONTENT_LENGTH": "0",
           "wsgi.url_scheme": "https", "wsgi.input": io.BytesIO()}
    seen = {}
    for row in lines[1:]:
        key, sep, value = row.partition(b":")
        key = key.lower()
        if not sep or key not in _HEADERS or key in seen or not re.fullmatch(rb"[\x20-\x7e]{1,4096}", value):
            raise Refused(400)
        value = value.strip(b" ").decode("ascii")
        if not value:
            raise Refused(400)
        seen[key] = value
        target = _HEADERS[key]
        if target is not None:
            env[target] = value
    if (seen.get(b"host") != host or seen.get(b"content-length","0") != "0"
            or seen.get(b"connection","close").lower() != "close"
            or seen.get(b"accept-encoding","identity") != "identity"
            or (path != PATH and b"x-aevrix-license" in seen)):
        raise Refused(400)
    return env


def dispatch_trusted_tls(raw, start, *, app, host):
    """Call only after verified private TLS framing; do not log the raw bytes."""
    try:
        env = browser_environ(raw, host=host)
    except Refused as exc:
        return Gateway.reply(start, exc.status)
    return app(env, start)
