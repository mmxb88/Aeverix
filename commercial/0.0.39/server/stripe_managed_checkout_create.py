"""Inactive, private Managed Checkout writer for an existing durable buyer binding."""
import time

from .beta import Denied
from .checkout_binding import CreateIntent
from .live_webhooks import valid
from .stripe_checkout import PATH, StripeLiveCheckoutRead
from .stripe_live_create import PRICE, PRODUCT
from .stripe_managed_checkout_request import MODE, build_managed_subscription
from .stripe_managed_checkout_retrieve import TASKORA_LIVE, StripeManagedCheckoutRetrieve
from remote_client import origin


class StripeManagedCheckoutCreate:
    """CheckoutBinding-compatible adapter; no route or implicit enablement.

    The injected server gate must assert verified buyer, market and operational
    readiness. The nonce belongs to the durable binding. Only resume returns a
    redirect, after the separate reader verifies a pinned-account GET.
    """

    def __init__(self, *, write_key, read_key, return_origin, permit, enabled=False):
        if type(enabled) is not bool or not callable(permit) or write_key == read_key:
            raise ValueError("distinct restricted credentials and explicit gate required")
        self._base = origin(return_origin)
        self._enabled = enabled
        self._permit = permit
        self.__write = StripeLiveCheckoutRead(key=write_key, price=PRICE, product=PRODUCT)
        self.__read = StripeManagedCheckoutRetrieve(key=read_key)

    def _allowed(self, intent):
        return (self._enabled is True and type(intent) is CreateIntent
                and (intent.price, intent.product) == (PRICE, PRODUCT)
                and valid(intent.customer, r"cus_[A-Za-z0-9_]{1,120}")
                and valid(intent.nonce, r"[0-9a-f]{64}")
                and type(intent.expires_at) is int
                and 0 < int(time.time()) < intent.expires_at < 2**63
                and self._permit(intent) is True)

    def create(self, intent):
        form = build_managed_subscription(intent, return_origin=self._base,
                                          permitted=self._allowed)
        account = self.__write._perform("/v1/account", form=None, idempotency=None)
        if account.get("object") != "account" or account.get("id") != TASKORA_LIVE:
            raise Denied()
        if not self._allowed(intent):
            raise Denied()
        row = self.__write._perform(PATH, form=form, idempotency=intent.nonce)
        session = row.get("id")
        self.__write._check_id(session)
        required = {"object": "checkout.session", "livemode": True,
                    "mode": "subscription", "client_reference_id": intent.nonce,
                    "customer": intent.customer, "status": "open",
                    "expires_at": intent.expires_at, "payment_status": "unpaid"}
        if any(type(row.get(k)) is not type(value) or row[k] != value
               for k, value in required.items()):
            raise Denied()
        managed, metadata = row.get("managed_payments"), row.get("metadata")
        if (type(managed) is not dict or managed.get("enabled") is not True
                or type(metadata) is not dict
                or any(metadata.get(k) != value for k, value in
                       {"project": "aevrix", "price_id": PRICE, "billing_mode": MODE}.items())):
            raise Denied()
        if not self._allowed(intent):
            raise Denied()
        return {"id": session, **required}

    def expired_unpaid(self, session, intent, *, now):
        if self._enabled is not True or self._permit(intent) is not True:
            raise Denied()
        return self.__read.expired_unpaid(session, intent, now=now)

    def resume(self, session, intent):
        if not self._allowed(intent):
            raise Denied()
        url = self.__read.resume_bound(session, intent)
        if not self._allowed(intent):
            raise Denied()
        return url
