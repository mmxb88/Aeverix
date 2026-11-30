"""Private buyer-bound Sandbox checkout and claim candidate; no public identity service."""
import json
import secrets
import threading
from urllib.parse import urlsplit

from remote_client import origin
from .beta import Denied
from .checkout_binding import AuthenticatedBuyer, CheckoutBinding
from .fulfillment import _process_plan
from .gateway import Budget, Gateway
from .invitations import Invitations
from .live_webhooks import valid
from .stripe_checkout import StripeSandboxCheckout
from .stripe_lookup import check
from .webhooks import Inbox


class SandboxBinding(CheckoutBinding):
    mode, live, app_id = 'test', False, 0x41455654

    @classmethod
    def _extra_schema(cls, db):
        db.execute('CREATE TABLE plans (session TEXT PRIMARY KEY NOT NULL, token TEXT NOT NULL UNIQUE)')

    def claim(self, *, adapter, inbox, invitations, entitlement_get):
        if (type(adapter) is not StripeSandboxCheckout or type(inbox) is not Inbox
                or type(invitations) is not Invitations or not callable(entitlement_get)
                or (adapter._price,adapter._product)!=self.policy):
            raise Denied()
        buyer=self._buyer()
        invoice,customer,subscription=self.verify_checkout(adapter.read,adapter.line_items)
        if self._buyer()!=buyer:
            raise Denied()
        with self._tx() as db:
            row=self._row(db,buyer)
            if row is None or row[5:]!=(subscription,invoice) or not self._valid_session(row[4]):
                raise Denied()
            session=row[4]
            existing=db.execute('SELECT token FROM plans WHERE session=?',(session,)).fetchone()
            token=existing[0] if existing else secrets.token_urlsafe(32)
            if not existing:
                db.execute('INSERT INTO plans VALUES (?,?)',(session,token))
        plan=dict(session=session,customer=customer,subscription=subscription,token=token)
        prefix='/v1/checkout/sessions/'+session

        def get(path, query, timeout):
            if path==prefix and not query:
                result=adapter.read(session)
                check(result,invoice=invoice,customer=customer,subscription=subscription,
                      client_reference_id=row[1])
                return result
            if path==prefix+'/line_items' and query=={'limit':2}:
                # The legacy strict contract also checks these zero fields.
                listing=adapter.line_items(session)
                item=listing['data'][0]
                if type(item.get('amount_discount')) is not int or type(item.get('amount_tax')) is not int:
                    raise Denied()
                return listing
            return entitlement_get(path,query,timeout)

        def guard():
            if self._buyer()!=buyer:
                raise Denied()

        # Uses the existing signed receipt prerequisite, trusted Stripe test
        # paid-evidence checks, one audit-transaction invite and fresh retries.
        _process_plan(inbox,invitations,plan,get,*self.policy,guard=guard)
        guard()
        if invitations.auth(token)!=(customer,subscription):
            raise Denied()
        return token


class SandboxBoundClaim:
    """Exact HTTPS route; trusted auth and preconfigured private state required."""

    def __init__(self, *, url, path, adapter, inbox, invitations, entitlement_get, validate_bearer):
        self.host=urlsplit(origin(url)).netloc.lower()
        self.path,self.adapter,self.inbox,self.invitations=path,adapter,inbox,invitations
        self.entitlement_get,self.validate_bearer=entitlement_get,validate_bearer
        self.budget=Budget()
        self.slots=threading.BoundedSemaphore(2)

    def __call__(self, env, start):
        def reply(code, data=b''):
            return Gateway.reply(start,code,data,'application/json' if data else 'text/plain')
        if env.get('PATH_INFO')!='/v1/sandbox/claim':
            return reply(404)
        if env.get('wsgi.url_scheme')!='https' or env.get('HTTP_HOST','').lower()!=self.host:
            return reply(400)
        if (env.get('SCRIPT_NAME') or env.get('QUERY_STRING')
                or env.get('CONTENT_LENGTH','') not in ('','0')
                or any(x in env for x in ('HTTP_ORIGIN','HTTP_COOKIE','HTTP_TRANSFER_ENCODING',
                                          'HTTP_RANGE','HTTP_CONTENT_LENGTH'))):
            return reply(400)
        if env.get('REQUEST_METHOD')!='POST':
            return reply(405)
        if not self.budget.admit():
            return reply(429)
        header=env.get('HTTP_AUTHORIZATION')
        if not valid(header,r'Bearer [A-Za-z0-9._~-]{32,2048}'):
            return reply(401)
        token=header[7:]
        if not self.slots.acquire(blocking=False):
            return reply(503)
        try:
            buyer=self.validate_bearer(token)
            if type(buyer) is not AuthenticatedBuyer or not valid(buyer.principal,r'[0-9a-f]{64}'):
                return reply(401)
            if not self.budget.admit(buyer.principal):
                return reply(429)

            def auth():
                current=self.validate_bearer(token)
                return current if type(current) is AuthenticatedBuyer and current==buyer else None

            binding=SandboxBinding(self.path,authenticate=auth,price=self.adapter._price,
                                   product=self.adapter._product)
            invitation=binding.claim(adapter=self.adapter,inbox=self.inbox,invitations=self.invitations,
                                     entitlement_get=self.entitlement_get)
            if auth() is None:
                raise Denied()
            return reply(200,json.dumps({'invitation':invitation},separators=(',',':')).encode('ascii'))
        except Denied:
            return reply(403)
        except Exception:
            return reply(503)
        finally:
            self.slots.release()
