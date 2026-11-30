"""Private Live HTTPS delivery rehearsal; no public listener or auth provider."""
import hashlib
import hmac
import json
import re
import threading
from urllib.parse import urlsplit

from build_live_package import build
from license_guard import LicenseError
from remote_client import origin
from .beta import Denied
from .checkout_binding import AuthenticatedBuyer, CheckoutBinding
from .gateway import Budget, Gateway
from .live_delivery import LiveDelivery
from .live_handoff import CANDIDATE_SHA256
from .live_webhooks import valid


class LiveGateway:
    """Requires external trusted TLS/framing and real principal authentication.

    validate_bearer is an operator-owned verifier, not a parser of caller-supplied
    identity/form/event fields. Trusted code owns verifier and provider adapters.
    Never derive scheme from forwarded headers. No customer or key in error texts.
    """

    def __init__(self, *, external_origin, source, paths, issuer, inbox, validate_bearer,
                 checkout_get, items_get):
        self.host = urlsplit(origin(external_origin)).netloc.lower()
        self.archive = build(source)
        self.digest = hashlib.sha256(self.archive).hexdigest()
        if not hmac.compare_digest(self.digest, CANDIDATE_SHA256):
            raise ValueError('package pin mismatch')
        self.checkout_path, self.delivery_path = paths
        self.issuer, self.inbox = issuer, inbox
        self.validate_bearer = validate_bearer
        self.checkout_get, self.items_get = checkout_get, items_get
        self.budget, self.slots = Budget(), threading.BoundedSemaphore(2)

    def __call__(self, env, start):
        def reply(status, body=b'', kind='text/plain', extra=()):
            return Gateway.reply(start, status, body, kind, extra)
        if env.get('wsgi.url_scheme') != 'https' or env.get('HTTP_HOST', '').lower() != self.host:
            return reply(400)
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING') or
                env.get('CONTENT_LENGTH', '') not in ('', '0') or
                any(k in env for k in ('HTTP_ORIGIN', 'HTTP_COOKIE', 'HTTP_TRANSFER_ENCODING',
                                       'HTTP_RANGE', 'HTTP_CONTENT_LENGTH'))):
            return reply(400)
        path = env.get('PATH_INFO')
        methods = {'/v1/live/license':'POST', '/v1/live/download':'GET'}
        if path not in methods:
            return reply(404)
        if env.get('REQUEST_METHOD') != methods[path]:
            return reply(405, extra=(('Allow',methods[path]),))
        if not self.budget.admit():
            return reply(429)
        auth = env.get('HTTP_AUTHORIZATION')
        if not valid(auth, r'Bearer [A-Za-z0-9._~-]{32,2048}'):
            return reply(401)
        token = auth[7:]
        license_token = env.get('HTTP_X_AEVRIX_LICENSE')
        if path == '/v1/live/license':
            if license_token is not None:
                return reply(400)
        elif not valid(license_token, r'[A-Za-z0-9_-]{1,1900}\.[A-Za-z0-9_-]{1,100}'):
            return reply(401)
        if not self.slots.acquire(blocking=False):
            return reply(503)
        try:
            verified = self.validate_bearer(token)
            if type(verified) is not AuthenticatedBuyer or not valid(verified.principal,r'[0-9a-f]{64}'):
                return reply(401)
            if not self.budget.admit(verified.principal):
                return reply(429)

            def authenticate():
                # Recurring verification checks revocation or ownership changes in
                # the IdP's authoritative session before local state is released.
                candidate = self.validate_bearer(token)
                return candidate if candidate == verified else None

            checkout = CheckoutBinding(self.checkout_path, authenticate=authenticate,
                                       price=self.issuer.price, product=self.issuer._policy.product)
            delivery = LiveDelivery(self.delivery_path, issuer=self.issuer,
                                    authorize_buyer=checkout.authorize_delivery)
            invoice, customer, sub = checkout.verify_checkout(self.checkout_get,self.items_get)
            order = dict(invoice=invoice, customer=customer, subscription=sub, current_cycle=True)
            if path == '/v1/live/license':
                bundle = delivery.issue_from_paid_receipt(self.inbox, **order)
                # The client must receive pinned verification trust independently;
                # a successful download does not prove file use.
                body = json.dumps({'license':bundle['license']},separators=(',',':')).encode('ascii')
                kind, extra = 'application/json', ()
            else:
                delivery.verify_committed(self.inbox, token=license_token, **order)
                body, kind = self.archive, 'application/zip'
                extra = (('X-Archive-SHA256',self.digest),
                         ('Content-Disposition','attachment; filename="aevrix-professional-live.zip"'))
            if authenticate() is None:
                raise Denied()
            return reply(200, body, kind, extra)
        except (Denied, LicenseError):
            return reply(403)
        except Exception:
            return reply(503)
        finally:
            self.slots.release()
