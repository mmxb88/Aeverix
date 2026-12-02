"""Private Managed fulfilment worker. Never mount this object as an HTTP app."""
import sqlite3
from pathlib import Path

from .beta import Denied
from .checkout_binding import CheckoutBinding
from .live_managed_archive import ManagedArchive
from .live_managed_current_delivery import ManagedCurrentDelivery
from .live_oidc_http import BuyerSessions
from .live_webhooks import LiveInbox
from .stripe_live_create import PRICE, PRODUCT


class ManagedFulfilment:
    """Use the exact checkout ledger, independent of anything in the return URL.

    Construct only in the signing process. Neither operation creates a session,
    accepts a provider identifier from a browser, or provisions a store.
    """
    def __init__(self, *, sessions, checkout_path, legacy_checkout_path, delivery_path,
                 inbox, signing_key, sandbox_public_key_hex, key, stripe_version,
                 admit, archive, enabled=False):
        if (type(sessions) is not BuyerSessions or type(inbox) is not LiveInbox
                or inbox.price != PRICE or type(enabled) is not bool or not callable(admit)
                or type(archive) is not bytes):
            raise ValueError("trusted Managed fulfilment policy required")
        self._checkout, self._legacy, self._delivery = (
            Path(p).absolute() for p in (checkout_path, legacy_checkout_path, delivery_path)
        )
        if (self._checkout.name != "managed-checkout.sqlite"
                or self._delivery.name != "managed-initial-delivery.db"
                or len({self._checkout, self._legacy, self._delivery, inbox.path}) != 4):
            raise ValueError("separate existing Managed stores required")
        self._sessions, self._inbox, self._archive, self._enabled = sessions, inbox, archive, enabled
        self._policy = dict(signing_key=signing_key, sandbox_public_key_hex=sandbox_public_key_hex,
                            key=key, stripe_version=stripe_version, admit=admit)

    def _assert_separate(self):
        # Local paths are operator-owned. This is an alias check, not a
        # guarantee against concurrent filesystem changes by same-UID code.
        ids = set()
        for path in (self._checkout, self._legacy, self._delivery, self._inbox.path):
            LiveInbox._private(path.parent, True)
            LiveInbox._private(path)
            st = path.stat()
            if st.st_nlink != 1 or (st.st_dev, st.st_ino) in ids:
                raise Denied()
            ids.add((st.st_dev, st.st_ino))

    def _for_buyer(self, token):
        if self._enabled is not True:
            raise Denied()
        buyer = self._sessions.resolve(token)
        if self._policy["admit"](buyer) is not True:
            raise Denied()
        self._assert_separate()

        def authenticate():
            current = self._sessions.resolve(token)
            if current != buyer:
                raise Denied()
            return current

        binding = CheckoutBinding(self._checkout, authenticate=authenticate,
                                  price=PRICE, product=PRODUCT)
        delivery = ManagedCurrentDelivery(self._delivery, binding=binding, inbox=self._inbox,
                                          enabled=True, create=False, **self._policy)
        return delivery, ManagedArchive(delivery=delivery, archive=self._archive, enabled=True)

    def complete_initial(self, token):
        try:
            delivery, _ = self._for_buyer(token)
            buyer = delivery._binding._buyer()
            with delivery._binding._tx() as db:
                row = delivery._binding._row(db,buyer)
            if row is not None and row[5] is not None and row[6] is not None:
                return delivery.issue_current()
            return delivery.issue_initial()
        except (ValueError, OSError, sqlite3.Error):
            raise Denied() from None

    def download(self, token, license_token):
        try:
            _, archive = self._for_buyer(token)
            return archive.download(license_token)
        except (ValueError, OSError, sqlite3.Error):
            raise Denied() from None
