"""Private, explicitly opt-in Managed renewal and download-token verification.

This component never opens or serves a client archive and defines no HTTP route.
An eventual authenticated route must separately bind to the intended artifact.
"""
from .beta import Denied
from .live_managed_initial_delivery import ManagedInitialDelivery, _InitialOnlyPolicy


class _CurrentCyclePolicy(_InitialOnlyPolicy):
    def _evaluate(self, customer, subscription, *, live_mode):
        if live_mode is not True:
            raise Denied()
        buyer, bound = self._gate._bound()
        if (customer != buyer.customer or subscription != bound[5]
                or self._admit(buyer) is not True):
            raise Denied()
        evidence = self._gate.prove_latest()
        if self._gate._bound(buyer) != (buyer, bound) or self._admit(buyer) is not True:
            raise Denied()
        return evidence


class ManagedCurrentDelivery(ManagedInitialDelivery):
    _policy_type = _CurrentCyclePolicy

    def _bound_purchase(self):
        buyer, bound = self._gate._bound()
        if self._admit(buyer) is not True:
            raise Denied()
        return dict(invoice=bound[6], customer=buyer.customer, subscription=bound[5])

    def issue_current(self):
        """Issue or recover only the latest confirmed paid cycle of this buyer."""
        return self._delivery.issue_from_paid_receipt(
            self._inbox, current_cycle=True, **self._bound_purchase()
        )

    def verify_download_token(self, token):
        """Validate a committed current-cycle token; never issue on this path."""
        self._delivery.verify_committed(
            self._inbox, token=token, current_cycle=True, **self._bound_purchase()
        )
