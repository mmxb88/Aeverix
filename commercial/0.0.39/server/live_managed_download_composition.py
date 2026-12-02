"""Private, default-off composition for an existing Managed download route.

Construct only in a trusted operator-owned process. Does not provision
stores, mount a route, create Checkout sessions, or start a listener.
"""
from pathlib import Path

from .checkout_binding import CheckoutBinding
from .live_managed_archive import ManagedArchive
from .live_managed_current_delivery import ManagedCurrentDelivery
from .live_managed_download_http import ManagedDownloadHttp
from .live_webhooks import LiveInbox
from .stripe_live_create import PRICE, PRODUCT


def build_managed_download(*, external_origin, sessions, binding_path, delivery_path,
                           inbox, signing_key, sandbox_public_key_hex, stripe_key,
                           stripe_version, admit, archive, enabled=False):
    if (type(enabled) is not bool or type(inbox) is not LiveInbox
            or not callable(admit) or type(archive) is not bytes):
        raise ValueError("trusted isolated Managed download configuration required")
    binding_path, delivery_path = Path(binding_path).absolute(), Path(delivery_path).absolute()
    if len({binding_path, delivery_path, inbox.path}) != 3:
        raise ValueError("separate existing Managed stores required")

    def for_request(*, authenticate):
        binding = CheckoutBinding(binding_path, authenticate=authenticate, price=PRICE, product=PRODUCT)
        delivery = ManagedCurrentDelivery(delivery_path, binding=binding, inbox=inbox,
                    signing_key=signing_key, sandbox_public_key_hex=sandbox_public_key_hex,
                    key=stripe_key, stripe_version=stripe_version, admit=admit,
                    enabled=True, create=False)
        return ManagedArchive(delivery=delivery, archive=archive, enabled=True)

    return ManagedDownloadHttp(external_origin=external_origin, sessions=sessions,
                               archive_for=for_request, enabled=enabled)
