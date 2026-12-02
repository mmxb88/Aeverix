"""Isolated, read-only Managed Checkout handoff for a durable binding.

Not used by the running pilot. The entry point is for the trusted binder's
saved session and CreateIntent, never a browser-supplied session ID.
"""
import time
from .beta import Denied
from .checkout_binding import CreateIntent
from .live_webhooks import valid
from .stripe_checkout import PATH, StripeLiveCheckoutRead
from .stripe_live_create import PRICE, PRODUCT
from .stripe_lookup import check
from .stripe_managed_checkout_request import MODE
from .stripe_managed_checkout_handoff import managed_handoff

TASKORA_LIVE = "acct_1SCgrfLjwDmmb2Wn"
_CURRENT_ACCOUNT = "/v1/account"
_EXPAND_ITEMS = "?expand%5B%5D=line_items"


class StripeManagedCheckoutRetrieve:
    """No provider POST, caller-supplied host, context header or redirects."""

    def __init__(self, *, key):
        self.__reader = StripeLiveCheckoutRead(key=key, price=PRICE, product=PRODUCT)

    def expired_unpaid(self, session, intent, *, now):
        """Prove a previously known session is terminally expired and unpaid."""
        self.__reader._check_id(session)
        if (type(intent) is not CreateIntent or (intent.price,intent.product)!=(PRICE,PRODUCT)
                or type(now) is not int or type(intent.expires_at) is not int
                or not 0 < intent.expires_at <= now):
            raise Denied()
        def read(path):
            return self.__reader._perform(path, form=None, idempotency=None)
        check(read(_CURRENT_ACCOUNT), object="account", id=TASKORA_LIVE)
        row = read(PATH + "/" + session)
        check(row, object="checkout.session", id=session, livemode=True, mode="subscription",
              status="expired", payment_status="unpaid", customer=intent.customer,
              client_reference_id=intent.nonce, expires_at=intent.expires_at,
              invoice=None, subscription=None, payment_link=None, recovered_from=None)
        check(row.get("managed_payments"), enabled=True)
        check(row.get("metadata"), project="aevrix", price_id=PRICE, billing_mode=MODE)
        return True

    def resume_bound(self, session, intent):
        self.__reader._check_id(session)
        if (type(intent) is not CreateIntent
                or (intent.price, intent.product) != (PRICE, PRODUCT)
                or not valid(intent.customer, r"cus_[A-Za-z0-9]{1,120}")
                or not valid(intent.nonce, r"[0-9a-f]{64}")
                or type(intent.expires_at) is not int
                or not 0 < int(time.time()) < intent.expires_at < 2**63):
            raise Denied()
        # Same non-routed, restricted Live bearer credential for both GETs.
        # Never fall back to a broader key or another account if this fails.
        account = self.__reader._perform(_CURRENT_ACCOUNT, form=None, idempotency=None)
        if (account.get("object") != "account" or account.get("id") != TASKORA_LIVE):
            raise Denied()
        row = self.__reader._perform(PATH + "/" + session + _EXPAND_ITEMS,
                                     form=None, idempotency=None)
        return managed_handoff(row, session=session, intent=intent, now=int(time.time()))
