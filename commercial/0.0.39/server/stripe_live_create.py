"""Live Checkout transport for a single AEVRIX subscription; not an HTTP route."""
from .beta import Denied
from .checkout_binding import CreateIntent
from .live_webhooks import valid
from .stripe_checkout import API_VERSION, PATH, StripeLiveCheckoutRead
from .stripe_lookup import check
from remote_client import origin

PRICE = 'price_1UgicRLjwDmmb2WnfcZQZGiT'
PRODUCT = 'prod_aevrix_professional'


class StripeLiveCheckoutCreate(StripeLiveCheckoutRead):
    """Private write adapter; the separately injected gate must fail closed.

    Call only with a CheckoutBinding intent and a separately scoped write key.
    `permit` belongs to the server, not the request; it must verify market and
    commercial readiness before any outbound call. The hosted billing address
    field does not itself limit which countries can buy.
    """

    def __init__(self, *, key, return_origin, permit, enabled=False):
        if type(enabled) is not bool or not callable(permit):
            raise ValueError('explicit Live launch gate required')
        self._enabled = enabled
        self._permit = permit
        self._base = origin(return_origin)
        super().__init__(key=key, price=PRICE, product=PRODUCT, version=API_VERSION)

    def create(self, intent):
        if (self._enabled is not True or type(intent) is not CreateIntent
                or not valid(intent.nonce, r'[0-9a-f]{64}')
                or not valid(intent.customer, r'cus_[A-Za-z0-9]{1,120}')
                or (intent.price, intent.product) != (PRICE, PRODUCT)
                or type(intent.expires_at) is not int or not 0 < intent.expires_at < 2**63
                or self._permit(intent) is not True):
            raise Denied()
        body = {
            'mode': 'subscription', 'customer': intent.customer,
            'client_reference_id': intent.nonce, 'expires_at': intent.expires_at,
            'line_items[0][price]': PRICE, 'line_items[0][quantity]': '1',
            'success_url': self._base + '/billing/checkout/complete',
            'cancel_url': self._base + '/billing/checkout/canceled',
            'automatic_tax[enabled]': 'true',
            'billing_address_collection': 'required',
            'customer_update[address]': 'auto',
            'customer_update[name]': 'auto',
            'tax_id_collection[enabled]': 'true',
            'tax_id_collection[required]': 'never',
            'metadata[project]': 'aevrix', 'metadata[price_id]': PRICE,
            'subscription_data[metadata][project]': 'aevrix',
            'subscription_data[metadata][price_id]': PRICE,
        }
        # The read adapter continues to refuse generic Live POST. Only this
        # fixed operation behind an explicit gate invokes the shared transport.
        row = self._perform(PATH, form=body, idempotency=intent.nonce)
        return self._handoff(row, intent)

    def resume(self, session, intent):
        """Recover the same open Checkout URL; never create a second session."""
        if self._enabled is not True or type(intent) is not CreateIntent or self._permit(intent) is not True:
            raise Denied()
        self._check_id(session)
        row = self._request(PATH+'/'+session)
        check(row, id=session)
        return self._handoff(row, intent)['handoff_url']

    def _handoff(self, row, intent):
        session = row.get('id')
        projected = self._projection(row, session)
        check(projected, status='open', payment_status='unpaid',
              client_reference_id=intent.nonce, customer=intent.customer,
              expires_at=intent.expires_at, currency='usd', amount_subtotal=1900,
              invoice=None, subscription=None)
        auto, ids = row.get('automatic_tax'), row.get('tax_id_collection')
        if (type(auto) is not dict or auto.get('enabled') is not True
                or auto.get('status') not in (None, 'requires_location_inputs', 'complete')
                or type(ids) is not dict or ids.get('enabled') is not True
                or row.get('billing_address_collection') != 'required'
                or not valid(row.get('url'), r'https://checkout\.stripe\.com/(?:c|g)/pay/'
                             + session + r'#[A-Za-z0-9._~%+\-]{1,4096}')):
            raise Denied()
        return dict(projected, handoff_url=row['url'])
