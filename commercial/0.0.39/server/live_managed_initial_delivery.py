"""New inactive private Managed composition; no HTTP or Checkout creation."""
from pathlib import Path

from .beta import Denied
from .checkout_binding import CheckoutBinding
from .live_delivery import LiveDelivery
from .live_license import LiveIssuer
from .live_managed_initial_binding import ManagedInitialBinder
from .live_managed_paid_gate import ManagedPaidGate
from .live_webhooks import LiveInbox
from .stripe_live_create import PRICE, PRODUCT
from .stripe_managed_invoice_retrieve import StripeManagedInvoiceRetrieve


class _InitialOnlyPolicy:
    price, product = PRICE, PRODUCT

    def __init__(self, gate, admit):
        self._gate, self._admit = gate, admit

    def _evaluate(self, customer, subscription, *, live_mode):
        if live_mode is not True:
            raise Denied()
        buyer, row = self._gate._bound()
        if (buyer.customer != customer or row[5] != subscription
                or self._admit(buyer) is not True):
            raise Denied()
        evidence = self._gate.prove_current(row[6])
        if self._gate._bound(buyer) != (buyer, row) or self._admit(buyer) is not True:
            raise Denied()
        return evidence


class ManagedInitialDelivery:
    _policy_type = _InitialOnlyPolicy

    def __init__(self, path, *, binding, inbox, signing_key, sandbox_public_key_hex,
                 key, stripe_version, admit, enabled=False, create=False):
        if (enabled is not True or type(create) is not bool or not callable(admit)
                or type(binding) is not CheckoutBinding or type(inbox) is not LiveInbox):
            raise ValueError("explicit isolated Managed delivery policy required")
        path = Path(path).absolute()
        if path.name != "managed-initial-delivery.db" or path in (binding.path, inbox.path):
            raise ValueError("separate Managed store required")
        self._binding, self._inbox, self._admit = binding, inbox, admit
        self._binder = ManagedInitialBinder(binding=binding, inbox=inbox, key=key,
                                           admit=admit, enabled=True)
        self._gate = ManagedPaidGate(binding=binding, inbox=inbox,
                                     retrieve=StripeManagedInvoiceRetrieve(key=key))
        issuer = LiveIssuer(signing_key=signing_key, sandbox_public_key_hex=sandbox_public_key_hex,
                            stripe_key=key, stripe_version=stripe_version, price=PRICE, product=PRODUCT)
        issuer._policy = self._policy_type(self._gate, admit)
        build = LiveDelivery.create if create else LiveDelivery
        self._delivery = build(path, issuer=issuer, authorize_buyer=self._authorize)

    def _authorize(self, invoice, customer, subscription, price):
        buyer = self._binding._buyer()
        if self._admit(buyer) is not True:
            return None
        principal = self._binding.authorize_delivery(invoice, customer, subscription, price)
        return principal if (self._binding._buyer() == buyer and self._admit(buyer) is True) else None

    def issue_initial(self):
        buyer = self._binding._buyer()
        if self._admit(buyer) is not True:
            raise Denied()
        link = self._binder.link_initial()
        if self._binding._buyer() != buyer or self._admit(buyer) is not True:
            raise Denied()
        return self._delivery.issue_from_paid_receipt(self._inbox, invoice=link.invoice_id,
                          customer=buyer.customer, subscription=link.subscription_id)
