"""Build an opt-in Managed Payments request; no transport and no grant of access."""
from .beta import Denied
from .checkout_binding import CreateIntent
from .live_webhooks import valid
from .stripe_live_create import PRICE, PRODUCT
from remote_client import origin

MODE = "managed-payments-v1"


def build_managed_subscription(intent, *, return_origin, permitted):
    if (type(intent) is not CreateIntent
            or (intent.price, intent.product) != (PRICE, PRODUCT)
            or not valid(intent.customer, r"cus_[A-Za-z0-9]{1,120}")
            or not valid(intent.nonce, r"[0-9a-f]{64}")
            or type(intent.expires_at) is not int or not 0 < intent.expires_at < 2**63
            or not callable(permitted) or permitted(intent) is not True):
        raise Denied()
    root = origin(return_origin)
    # Stripe controls taxes, local presentment and eligible payment methods in
    # this mode. No standard Checkout tax flags or account-wide settings here.
    form = {
        "mode": "subscription",
        "integration_identifier": "aevrix-managed-hnxvqfpa",
        "customer": intent.customer,
        "client_reference_id": intent.nonce,
        "expires_at": intent.expires_at,
        "line_items[0][price]": PRICE,
        "line_items[0][quantity]": "1",
        "success_url": root + "/billing/checkout/complete",
        "cancel_url": root + "/billing/checkout/canceled",
        "managed_payments[enabled]": "true",
    }
    for prefix in ("metadata", "subscription_data[metadata]"):
        for name, value in (("project", "aevrix"), ("price_id", PRICE), ("billing_mode", MODE)):
            form[f"{prefix}[{name}]"] = value
    return form
