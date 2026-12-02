"""Verify an authenticated Managed Checkout retrieve before redirect.

This is not payment evidence and never grants access. The caller must pass
an independently retrieved session (expand[]=line_items) from the pinned
Stripe account, using only the session ID returned by create or saved locally.
"""
from .beta import Denied
from .checkout_binding import CreateIntent
from .live_webhooks import valid
from .stripe_managed_checkout_request import MODE, PRICE
from .stripe_live_create import PRODUCT


def managed_handoff(row, *, session, intent, now):
    if (type(row) is not dict or not valid(session, r"cs_live_[A-Za-z0-9]{1,200}")
            or type(intent) is not CreateIntent
            or (intent.price, intent.product) != (PRICE, PRODUCT)
            or not valid(intent.customer, r"cus_[A-Za-z0-9]{1,120}")
            or not valid(intent.nonce, r"[0-9a-f]{64}")
            or type(now) is not int or type(intent.expires_at) is not int
            or not 0 < now < intent.expires_at < 2**63
            or type(row.get("expires_at")) is not int
            or row["expires_at"] != intent.expires_at
            or row.get("id") != session
            or row.get("object") != "checkout.session"
            or row.get("livemode") is not True
            or row.get("mode") != "subscription"
            or row.get("status") != "open"
            or row.get("payment_status") != "unpaid"
            or row.get("currency") != "usd"
            or row.get("customer") != intent.customer
            or row.get("client_reference_id") != intent.nonce
            or any(k not in row or row[k] is not None
                   for k in ("invoice", "subscription", "payment_link"))
            or type(row.get("amount_subtotal")) is not int or row["amount_subtotal"] != 1900):
        raise Denied()
    managed, metadata = row.get("managed_payments"), row.get("metadata")
    if (type(managed) is not dict or managed.get("enabled") is not True
            or type(metadata) is not dict or metadata.get("project") != "aevrix"
            or metadata.get("price_id") != PRICE or metadata.get("billing_mode") != MODE):
        raise Denied()
    items = row.get("line_items")
    if (type(items) is not dict or items.get("object") != "list"
            or items.get("has_more") is not False
            or type(items.get("data")) is not list or len(items["data"]) != 1):
        raise Denied()
    item = items["data"][0]
    if (type(item) is not dict or item.get("object") != "item"
            or type(item.get("quantity")) is not int or item["quantity"] != 1
            or type(item.get("amount_subtotal")) is not int or item["amount_subtotal"] != 1900
            or item.get("currency") != "usd"):
        raise Denied()
    price = item.get("price")
    if (type(price) is not dict or price.get("object") != "price"
            or price.get("id") != PRICE or price.get("product") != PRODUCT
            or price.get("type") != "recurring" or price.get("currency") != "usd"
            or type(price.get("unit_amount")) is not int or price["unit_amount"] != 1900):
        raise Denied()
    recurring = price.get("recurring")
    if (type(recurring) is not dict or recurring.get("interval") != "month"
            or type(recurring.get("interval_count")) is not int
            or recurring["interval_count"] != 1):
        raise Denied()
    url = row.get("url")
    if not valid(url, r"https://checkout\.stripe\.com/(?:c|g)/pay/" + session
                 + r"#[A-Za-z0-9._~%+\-]{1,4096}"):
        raise Denied()
    return url
