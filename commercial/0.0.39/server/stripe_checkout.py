"""Restricted provider adapter; no registration, public login, Live POST, or SDK side effects."""
import json
import re
import urllib.parse
import urllib.request

from remote_client import origin
from .beta import Denied
from .checkout_binding import CreateIntent
from .live_webhooks import unique, valid
from .stripe_lookup import check, one
from .stripe_money_policy import MAX_EXCLUSIVE_ADDON_MULTIPLE, cents

API = 'https://api.stripe.com'
PATH = '/v1/checkout/sessions'
API_VERSION = '2026-11-18.endive'
MAX_RESPONSE_BYTES = 256 * 1024


class CheckoutUnavailable(Exception):
    """Generic upstream error. May mean POST outcome is ambiguous."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise CheckoutUnavailable('Checkout redirect refused')


class _ReadOnlyCheckout:
    _live = False
    _mode = 'test'

    def __init__(self, *, key, price, product, version=API_VERSION):
        if not valid(key, rf'rk_{self._mode}_[A-Za-z0-9_]{{1,240}}'):
            raise ValueError('wrong restricted Checkout credential')
        if (not valid(price,r'price_[A-Za-z0-9]{1,120}')
                or not valid(product,r'prod_[A-Za-z0-9_]{1,123}')
                or not valid(version,r'20[0-9]{2}-[0-9]{2}-[0-9]{2}\.[a-z]+')):
            raise ValueError('fixed Checkout configuration required')
        self._key = key
        self._version = version
        self._price, self._product = price, product
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())

    def _request(self, path, *, form=None, idempotency=None):
        if form is not None:
            if (self._live or getattr(self,'_allow_create',False) is not True
                    or path!=PATH or not valid(idempotency,r'[0-9a-f]{64}')):
                raise Denied()
        elif (idempotency is not None
              or not valid(path, re.escape(PATH) + rf'/cs_{self._mode}_[A-Za-z0-9]{{1,120}}(?:/line_items\?limit=2)?')):
            raise Denied()
        return self._perform(path, form=form, idempotency=idempotency)

    def _perform(self, path, *, form, idempotency):
        headers={'Authorization':'Bearer '+self._key, 'Stripe-Version':self._version,
                 'Accept':'application/json'}
        method = 'GET'
        body = None
        if form is not None:
            method = 'POST'
            body = urllib.parse.urlencode(form).encode('ascii')
            headers['Content-Type']='application/x-www-form-urlencoded'
            headers['Idempotency-Key']=idempotency
        try:
            req=urllib.request.Request(API+path,data=body,headers=headers,method=method)
            with self._opener.open(req,timeout=2) as resp:
                # Fail closed even if a custom or incorrect opener followed a redirect.
                if resp.status != 200 or resp.geturl()!=req.full_url:
                    raise CheckoutUnavailable()
                payload=resp.read(MAX_RESPONSE_BYTES+1)
                if len(payload)>MAX_RESPONSE_BYTES:
                    raise CheckoutUnavailable()
                result=json.loads(payload,object_pairs_hook=unique)
                if type(result) is not dict:
                    raise CheckoutUnavailable()
                return result
        except Exception:
            raise CheckoutUnavailable('Checkout provider request unsuccessful') from None

    def _check_id(self, session):
        if not valid(session,rf'cs_{self._mode}_[A-Za-z0-9]{{1,120}}'):
            raise Denied()

    def _projection(self, row, session):
        self._check_id(session)
        check(row, id=session, object='checkout.session', livemode=self._live, mode='subscription')
        keys=('id','object','livemode','mode','status','payment_status','customer',
              'client_reference_id','expires_at','subscription','invoice','currency',
              'amount_subtotal','amount_total')
        value={key:row[key] for key in keys if key in row}
        for key,pattern in {'customer':r'cus_[A-Za-z0-9]{1,120}',
                            'subscription':r'sub_[A-Za-z0-9]{1,120}',
                            'invoice':r'in_[A-Za-z0-9]{1,120}',
                            'client_reference_id':r'[0-9a-f]{64}',
                            'status':r'open|complete|expired',
                            'payment_status':r'paid|unpaid|no_payment_required',
                            'currency':r'[a-z]{3}'}.items():
            if key in value and value[key] is not None and not valid(value[key],pattern):
                raise Denied()
        if any(k in value and value[k] is not None and
               (type(value[k]) is not int or not 0<=value[k]<2**63)
               for k in ('expires_at','amount_subtotal','amount_total')):
            raise Denied()
        details=row.get('total_details')
        if type(details) is dict:
            value['total_details']={k:details[k] for k in ('amount_discount','amount_shipping','amount_tax')
                                    if k in details}
            if any(type(v) is not int or not 0<=v<2**63 for v in value['total_details'].values()):
                raise Denied()
        if self._live and 'automatic_tax' in row and row['automatic_tax'] is not None:
            auto = row['automatic_tax']
            if (type(auto) is not dict or type(auto.get('enabled')) is not bool
                    or auto.get('status') not in (None, 'complete', 'requires_location_inputs', 'failed')):
                raise Denied()
            # Only policy inputs survive, never tax liability or address data.
            value['automatic_tax'] = {'enabled': auto['enabled'], 'status': auto.get('status')}
        return value

    def read(self, session):
        self._check_id(session)
        return self._projection(self._request(PATH+'/'+session),session)

    def line_items(self, session):
        self._check_id(session)
        raw=self._request(PATH+'/'+session+'/line_items?limit=2')
        try:
            check(raw,url=PATH+'/'+session+'/line_items')
            item=one(raw)
            price=item['price']
            tax = cents(item['amount_tax'], 1900 * MAX_EXCLUSIVE_ADDON_MULTIPLE if self._live else 0)
            check(item,object='item', quantity=1, currency='usd', amount_subtotal=1900,
                  amount_total=1900+tax, amount_discount=0)
            if self._live and 'tax_behavior' in price and price['tax_behavior'] not in (
                    'exclusive', 'inclusive', 'unspecified'):
                raise Denied()
            check(price,id=self._price,product=self._product,livemode=self._live,currency='usd',
                  unit_amount=1900,type='recurring')
            check(price['recurring'],interval='month',interval_count=1,usage_type='licensed')
        except (KeyError,IndexError,TypeError,ValueError):
            raise Denied() from None
        return {'object':'list','has_more':False,'data':[dict(
            object='item',quantity=item['quantity'],currency=item['currency'],
            amount_subtotal=item['amount_subtotal'],amount_total=item['amount_total'],
            amount_discount=item['amount_discount'],amount_tax=item['amount_tax'],
            price=dict(id=price['id'],product=price['product'],livemode=price['livemode'],
                       currency=price['currency'],unit_amount=price['unit_amount'],type=price['type'],
                       recurring={k:price['recurring'][k] for k in ('interval','interval_count','usage_type')},
                       **({'tax_behavior':price['tax_behavior']}
                          if self._live and 'tax_behavior' in price else {})))]}


class StripeLiveCheckoutRead(_ReadOnlyCheckout):
    """Live diagnostics only. No Checkout creation method exists."""
    _live = True
    _mode = 'live'


class StripeSandboxCheckout(_ReadOnlyCheckout):
    """Sandbox-only. Explicit operator opt-in required even for test creation."""

    def __init__(self, *, key, price, product, return_origin, allow_create=False,
                 test_tax_checkout=False, version=API_VERSION):
        if type(allow_create) is not bool or type(test_tax_checkout) is not bool:
            raise ValueError('explicit operator create policy required')
        self._base = origin(return_origin)
        self._allow_create = allow_create
        self._test_tax_checkout = test_tax_checkout
        super().__init__(key=key,price=price,product=product,version=version)

    def handoff(self, session):
        """Trusted operator only; return an open Checkout target, never payment evidence."""
        self._check_id(session)
        row=self._request(PATH+'/'+session)
        projection=self._projection(row,session)
        check(projection,status='open')
        self._check_test_tax(row)
        return self._with_handoff(row,projection,session)

    def _check_test_tax(self, row):
        if self._test_tax_checkout:
            tax, ids = row.get('automatic_tax'), row.get('tax_id_collection')
            if (type(tax) is not dict or tax.get('enabled') is not True
                    or type(ids) is not dict or ids.get('enabled') is not True
                    or row.get('billing_address_collection') != 'required'):
                raise Denied()

    @staticmethod
    def _with_handoff(row, projection, session):
        if not valid(row.get('url'),
                     r'https://checkout\.stripe\.com/(?:c|g)/pay/'+session+r'#[A-Za-z0-9._~%+-]{1,4096}'):
            raise Denied()
        return dict(projection,handoff_url=row['url'])

    def create(self, intent):
        """Trusted server only: intent from durable binder, never HTTP input."""
        if (not self._allow_create or type(intent) is not CreateIntent
                or not valid(intent.nonce,r'[0-9a-f]{64}')
                or not valid(intent.customer,r'cus_[A-Za-z0-9]{1,120}')
                or (intent.price,intent.product) != (self._price,self._product)
                or type(intent.expires_at) is not int or not 0 < intent.expires_at < 2**63):
            raise Denied()
        fields={'mode':'subscription','customer':intent.customer,
                'client_reference_id':intent.nonce,'expires_at':intent.expires_at,
                'line_items[0][price]':self._price,'line_items[0][quantity]':'1',
                'success_url':self._base+'/billing/checkout/complete',
                'cancel_url':self._base+'/billing/checkout/canceled',
                'metadata[project]':'aevrix','metadata[price_id]':self._price,
                'subscription_data[metadata][project]':'aevrix',
                'subscription_data[metadata][price_id]':self._price}
        if self._test_tax_checkout:
            # Rehearsal only. Use a dedicated test customer without a shipping
            # address. Billing collection is not a country restriction.
            fields.update({
                'automatic_tax[enabled]':'true',
                'billing_address_collection':'required',
                'customer_update[address]':'auto',
                'tax_id_collection[enabled]':'true',
                'tax_id_collection[required]':'never',
                'customer_update[name]':'auto',
                'integration_identifier':'aevrix-sandbox-tax-qmrkpdvw',
            })
        result=self._request(PATH,form=fields,idempotency=intent.nonce)
        self._check_test_tax(result)
        session=result.get('id')
        projection=self._projection(result,session)
        check(projection,status='open',customer=intent.customer,
              client_reference_id=intent.nonce,expires_at=intent.expires_at)
        # Checkout URL is an opaque provider handoff, not evidence. It is never
        # returned from authoritative payment readback.
        return self._with_handoff(result,projection,session)
