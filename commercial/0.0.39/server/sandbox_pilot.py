"""Opt-in private Sandbox pilot composition; not a login system or deployment."""
import hashlib
import hmac
import json
from pathlib import Path
from urllib.parse import urlsplit

from license_guard import unique
from remote_client import origin
from .audit_ops import read_private
from .beta import Denied
from .checkout_binding import AuthenticatedBuyer
from .gateway import Gateway
from .invitations import Invitations, digest
from .live_webhooks import valid
from .run import ARCHIVE_SHA256
from .sandbox_binding import SandboxBinding, SandboxBoundClaim
from .stripe_checkout import StripeSandboxCheckout
from .stripe_lookup import StripeLookup
from .webhook_http import WebhookEndpoint
from .webhooks import Inbox


class ApprovedPilotBuyer:
    """Verify exactly one locally provisioned opaque 256-bit test credential."""

    def __init__(self, path):
        value=json.loads(read_private(path,4096),object_pairs_hook=unique)
        if (type(value) is not dict or set(value)!={'principal','customer','credential_sha256'}
                or not valid(value['principal'],r'[0-9a-f]{64}')
                or not valid(value['customer'],r'cus_[A-Za-z0-9]{1,120}')
                or not valid(value['credential_sha256'],r'[0-9a-f]{64}')):
            raise ValueError('invalid private pilot credential configuration')
        self.buyer=AuthenticatedBuyer(value['principal'],value['customer'])
        self._credential_sha=value['credential_sha256']

    def __call__(self, credential):
        try:
            observed=digest(credential)
        except (Denied, ValueError, TypeError):
            return None
        return self.buyer if hmac.compare_digest(observed,self._credential_sha) else None


def assemble_pilot(gateway, *, external_origin, inbox, binding_path, adapter,
                   webhook_secret, buyer_path):
    """Opt-in exact buyer-claim + signed webhook + existing archive routes.

    Operator independently approves and privately provisions the buyer. Bootstrap
    is read-only; does not register a webhook, expose a listener or create Checkout.
    Durable state and secrets must stay entirely isolated from any Live service.
    """
    if (type(gateway) is not Gateway or type(inbox) is not Inbox
            or type(adapter) is not StripeSandboxCheckout):
        raise ValueError('Sandbox components required')
    beta=gateway.beta
    lookup=beta.lookup
    if (type(beta.registry) is not Invitations or beta.registry.audit is None
            or beta.registry.checkpoint is None or type(lookup) is not StripeLookup
            or (lookup.price,lookup.product)!=(adapter._price,adapter._product)
            or lookup.amount!=1900 or lookup.currency!='usd' or beta.price!=lookup.price
            or beta.digest!=ARCHIVE_SHA256
            or not hmac.compare_digest(hashlib.sha256(beta.archive).hexdigest(),ARCHIVE_SHA256)):
        raise ValueError('audited sandbox policy and pinned original archive required')
    if (origin(external_origin)!=adapter._base
            or urlsplit(external_origin).netloc.lower()!=gateway.host):
        raise ValueError('wrong Sandbox pilot origin')
    paths=[inbox.path,beta.registry.path,Path(binding_path),Path(buyer_path)]
    if any(not p.is_absolute() for p in paths) or any(p.samefile(q) for i,p in enumerate(paths) for q in paths[:i]):
        raise ValueError('separate absolute private Sandbox state required')
    buyer=ApprovedPilotBuyer(buyer_path)
    SandboxBinding(binding_path,authenticate=lambda:buyer.buyer,price=lookup.price,product=lookup.product)
    claim=SandboxBoundClaim(url=external_origin,path=binding_path,adapter=adapter,inbox=inbox,
                            invitations=beta.registry,entitlement_get=lookup.get,
                            validate_bearer=buyer)
    claim.slots=gateway.slots
    webhook=WebhookEndpoint(inbox,webhook_secret,gateway.host)

    def app(env,start):
        path=env.get('PATH_INFO')
        if path=='/v1/sandbox/claim':
            return claim(env,start)
        if path=='/v1/stripe/webhook':
            return webhook(env,start)
        if path in ('/healthz','/v1/license','/v1/download'):
            return gateway(env,start)
        # Deliberately not the older unbound claim or any Live route.
        return Gateway.reply(start,404)

    return app
