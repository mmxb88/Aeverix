"""Unmounted private WSGI routes. This does not modify documented ingress."""
import hmac

from .gateway import Gateway
from .live_managed_browser_checkout import ManagedBrowserCheckout, PATH as CHECKOUT
from .live_managed_delivery_relay import AUTH_ENV, _grant, private_delivery
from .live_managed_download_http import ManagedDownloadHttp
from .live_managed_return_http import ManagedReturnHttp
from .live_oidc_http import BuyerSessions
from .live_webhooks import valid


def build_private_bundle(*, sessions, checkout, completion, download, grant, enabled=False):
    if (type(sessions) is not BuyerSessions or type(checkout) is not ManagedBrowserCheckout
            or type(completion) is not ManagedReturnHttp or type(download) is not ManagedDownloadHttp
            or type(enabled) is not bool or checkout.sessions is not sessions
            or completion._worker._sessions is not sessions or download._sessions is not sessions
            or checkout.origin != completion._origin or completion._origin != download._origin
            or checkout.path != completion._worker._checkout
            or checkout.legacy_path != completion._worker._legacy
            or (enabled and (checkout.enabled is not True or completion._enabled is not True
                            or download._enabled is not True))):
        raise ValueError("the same buyer sessions and checkout binding must serve all Managed routes")
    grant = _grant(grant)
    delivery = private_delivery(completion=completion, download=download, grant=grant, enabled=enabled)

    def app(env, start):
        if not enabled:
            return Gateway.reply(start, 404)
        if env.get("PATH_INFO") != CHECKOUT:
            return delivery(env, start)
        presented = env.get(AUTH_ENV)
        if not valid(presented, r"[A-Za-z0-9_-]{43}") or not hmac.compare_digest(presented, grant):
            return Gateway.reply(start, 403)
        copied = dict(env)
        del copied[AUTH_ENV]
        return checkout(copied, start)

    return app
