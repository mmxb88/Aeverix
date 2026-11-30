"""Optional public Stripe Sandbox capture route; no listener or deployments."""
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit

from remote_client import origin, private_path
from .beta import Denied
from .gateway import Gateway, Budget
from .invitations import digest
from .live_webhooks import valid
from .sandbox_receipt_handoff import relay_bytes
from .webhooks import authenticate, MAX_BODY, Rejected

ROUTE='/v1/stripe/sandbox/checkout-handoff'


class SandboxCapture:
    """Authenticate and forward one exact original signed Sandbox Checkout.

    Trusted external HTTPS ingress must enforce raw target, header/framing and
    total-read deadlines before WSGI, and redact all request data in logs.
    No storage, fetch route, provider credentials or client-selectable receiver.
    """

    def __init__(self, *, external_origin, receiver_origin, receiver_ca, checkout_session,
                 webhook_secret, relay_credential, allow=False, clock=time.time):
        if (allow is not True or not callable(clock)
                or not valid(checkout_session,r'cs_test_[A-Za-z0-9]{1,120}')
                or not valid(webhook_secret,r'whsec_[A-Za-z0-9_]{16,200}')):
            raise Denied()
        self.host=urlsplit(origin(external_origin)).netloc.lower()
        self._receiver=origin(receiver_origin)
        if urlsplit(self._receiver).netloc.lower()==self.host:
            raise Denied()
        self._ca=private_path(Path(receiver_ca))
        digest(relay_credential)
        self._session=checkout_session
        self._secret=webhook_secret
        self._relay=relay_credential
        self.clock=clock
        self._slots=threading.BoundedSemaphore(2)
        self._budget=Budget(total=30,identity=1)

    def __call__(self, env, start):
        def reply(code):
            return Gateway.reply(start,code)
        if env.get('PATH_INFO')!=ROUTE:
            return reply(404)
        if env.get('wsgi.url_scheme')!='https' or env.get('HTTP_HOST','').lower()!=self.host:
            return reply(400)
        if env.get('REQUEST_METHOD')!='POST':
            return reply(405)
        n=env.get('CONTENT_LENGTH','')
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING')
                or env.get('CONTENT_TYPE')!='application/json'
                or not valid(n,r'[1-9][0-9]{0,5}') or int(n)>MAX_BODY
                or any(k in env for k in ('HTTP_ORIGIN','HTTP_COOKIE','HTTP_AUTHORIZATION',
                   'HTTP_RANGE','HTTP_CONTENT_LENGTH','HTTP_CONTENT_ENCODING','HTTP_TRANSFER_ENCODING'))):
            return reply(400)
        sig=env.get('HTTP_STRIPE_SIGNATURE')
        if not valid(sig,r'[A-Za-z0-9=,]{1,2048}'):
            return reply(400)
        if not self._budget.admit():
            return reply(429)
        if not self._slots.acquire(blocking=False):
            return reply(503)
        try:
            try:
                raw=env['wsgi.input'].read(int(n))
                if type(raw) is not bytes or len(raw)!=int(n):
                    return reply(400)
                event=authenticate(raw,sig,self._secret,int(self.clock()))
                if event is None or event[1:]!=('checkout.session.completed',self._session):
                    return reply(403)
            except (Rejected,ValueError,TypeError):
                return reply(403)
            relay_bytes(receiver_origin=self._receiver,cafile=self._ca,raw=raw,signature=sig,
                        credential=self._relay,allow=True)
            # relay_bytes returns only on verified, empty durable receiver 204.
            return reply(204)
        except Exception:
            return reply(503)
        finally:
            self._slots.release()
