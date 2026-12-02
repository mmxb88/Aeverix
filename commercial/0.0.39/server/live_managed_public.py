"""Opt-in self-service enrollment. Stripe determines Managed eligibility at Checkout.

No provider calls on construction. No client-supplied customer ID, geography,
price or entitlement. Existing paid customers can sign in while sales are held.
"""
from .beta import Denied
from .gateway import Budget
from threading import BoundedSemaphore
from .live_customer_enrollment import CustomerEnrollment, StripeLiveCustomerEnrollment
from .live_buyer_identity import LiveBuyerDirectory
from .live_webhooks import valid
from .stripe_managed_checkout_retrieve import TASKORA_LIVE


class TaskoraCustomerEnrollment(StripeLiveCustomerEnrollment):
    def _account(self, adapter):
        row = adapter._perform('/v1/account', form=None, idempotency=None)
        if row.get('object') != 'account' or row.get('id') != TASKORA_LIVE:
            raise Denied()

    def create(self, intent):
        self._account(self._writer)
        return super().create(intent)

    def retrieve(self, customer):
        self._account(self)
        return super().retrieve(customer)


class PublicManagedAdmission:
    """Verified OIDC subjects only; preserve durable bindings and disabled buyers."""
    def __init__(self, *, directory, read_key, customer_write_key, checkout_write_key, hold):
        if (type(directory) is not LiveBuyerDirectory or type(hold) is not bool
                or not valid(checkout_write_key, r'rk_live_[A-Za-z0-9_]{1,240}')
                or len({read_key, customer_write_key, checkout_write_key}) != 3):
            raise ValueError('public admission requires separate restricted credentials')
        self._directory, self._hold = directory, hold
        self.issuer, self.audience = directory.issuer, directory.audience
        self._provider = TaskoraCustomerEnrollment(read_key=read_key,
            write_key=customer_write_key, enabled=not hold)
        self._enrollment = CustomerEnrollment(directory,
            permit=lambda principal: not self._hold and valid(principal, r'[0-9a-f]{64}'))
        self._enrollment.verify_schema()
        self._budget = Budget(total=30, identity=3, window=60)
        self._slots = BoundedSemaphore(2)

    def resolve(self, verified_subject):
        # Identity type, issuer, audience and subject are checked by directory.
        # If the buyer is disabled, enrollment._reserve also denies it.
        try:
            buyer = self._directory.resolve(verified_subject)
        except Denied:
            if self._hold:
                raise
            principal = self._directory.principal(verified_subject)
            if (not self._budget.admit() or not self._budget.admit(principal)
                    or not self._slots.acquire(blocking=False)):
                raise Denied()
            try:
                buyer = self._enrollment.enroll(verified_subject,
                    create_customer=self._provider.create, read_customer=self._provider.retrieve)
            finally:
                self._slots.release()
        if not self.admit(buyer):
            raise Denied()
        return buyer

    def admit(self, buyer):
        return self._directory.recheck_buyer(buyer) is True

    def recheck_buyer(self, buyer):
        return self.admit(buyer)


def initialize_public_enrollment(env, *, state=None):
    """Explicit operator migration; never called by compose or HTTP requests."""
    from pathlib import Path
    import os
    from .live_render_runtime import STATE, SERVICE, STORES, PREFIX, seed
    from .live_state_bootstrap import READY, INTENT
    from .google_sandbox_login import ISSUER
    from .live_webhooks import LiveInbox

    state = STATE if state is None else Path(state).absolute()
    if (env.get('RENDER') != 'true' or env.get('RENDER_SERVICE_TYPE') != 'pserv'
            or env.get('RENDER_SERVICE_ID') != SERVICE
            or env.get(PREFIX+'MANAGED_PUBLIC_INIT') != '1'
            or state.resolve(strict=True) != state
            or (state == STATE and not state.parent.is_mount())):
        raise ValueError('explicit private public-enrollment migration required')
    LiveInbox._private(state, True)
    LiveInbox._private(state/READY)
    with (state/READY).open('rb') as marker:
        ready = marker.read(64) == b'aevrix-live-state-v1\n'
    if not ready or os.path.lexists(state/INTENT):
        raise ValueError('legacy state incomplete')
    directory = LiveBuyerDirectory(state/STORES[1], issuer=ISSUER,
        audience=env[PREFIX+'GOOGLE_CLIENT'], key=seed(env[PREFIX+'BUYERS_KEY_HEX']))
    enrollment = CustomerEnrollment(directory, permit=lambda _: False)
    enrollment.initialize()
    enrollment.verify_schema()


if __name__ == '__main__':
    import os
    initialize_public_enrollment(os.environ)
