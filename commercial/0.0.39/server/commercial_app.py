"""Compose the private Sandbox endpoints without starting a listener."""
import os
from pathlib import Path

from .claim_http import ClaimEndpoint
from .delivery import Claims
from .webhook_http import WebhookEndpoint
from .webhooks import Inbox


def assemble(gateway, inbox, claims, secret):
    """Use one audited registry and one shared claim/license/download work ceiling."""
    from .gateway import Gateway
    from .stripe_lookup import StripeLookup
    if not isinstance(gateway, Gateway) or not isinstance(gateway.beta.lookup, StripeLookup):
        raise ValueError('strict sandbox gateway required')
    beta, lookup = gateway.beta, gateway.beta.lookup
    if lookup.amount != 1900 or lookup.currency != 'usd' or beta.price != lookup.price:
        raise ValueError('sandbox price policy mismatch')
    if not isinstance(inbox, Inbox) or not isinstance(claims, Claims):
        raise ValueError('private receipt and grant stores required')
    if inbox.path.samefile(beta.registry.path):
        raise ValueError('separate receipt store required')
    claim = ClaimEndpoint(claims, inbox, beta.registry, lookup.get,
                          lookup.price, lookup.product, gateway.host)
    claim.slots = gateway.slots
    webhook = WebhookEndpoint(inbox, secret, gateway.host)

    def app(env, start):
        path = env.get('PATH_INFO')
        if path == '/v1/claim':
            return claim(env, start)
        if path == '/v1/stripe/webhook':
            return webhook(env, start)
        return gateway(env, start)

    return app


def build(config_path, environ=None, transport_factory=None):
    """Explicit startup only; no state creation, network calls or deployment."""
    from .hosted import build as build_gateway
    env = os.environ if environ is None else environ
    paths = [env.get(name, '') for name in ('AEVRIX_WEBHOOK_INBOX', 'AEVRIX_CLAIM_DIR')]
    if any(not isinstance(p, str) or not Path(p).is_absolute() for p in paths):
        raise ValueError('absolute private commercial paths required')
    inbox, claims = Inbox(paths[0]), Claims(paths[1])
    options = {} if transport_factory is None else {'transport_factory': transport_factory}
    gateway = build_gateway(config_path, env, **options)
    return assemble(gateway, inbox, claims, env.get('AEVRIX_STRIPE_WEBHOOK_SECRET', ''))


def create_app():
    return build(os.environ.get('AEVRIX_HOSTED_CONFIG', ''))
