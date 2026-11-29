"""Operator-only fulfillment of an already completed Stripe sandbox Checkout.
Never accepts a browser redirect as payment proof; never creates a payment.
"""
import argparse
import os
import re
import sys
import time
from .admin import save_invitation
from .beta import Denied
from .invitations import Invitations
from .audit_ops import add_registry_flags, open_registry
from .stripe_lookup import StripeTestGET, StripeLookup, check, one, ident, Unavailable


def fulfill(get, registry, session, customer, subscription, price, product, ttl=86400):
    """Trusted administrator must independently verify customer's ownership.
    Existing invitations (including revoked ones) cannot be reissued here.
    """
    if not isinstance(session,str) or not re.fullmatch(r'cs_test_[A-Za-z0-9]{1,120}',session):
        raise Denied()
    ident(customer,'cus_'); ident(subscription,'sub_')
    start=time.monotonic()
    def bounded(path, query, timeout):
        remaining=10-(time.monotonic()-start)
        if remaining<=0: raise Unavailable('fulfillment deadline')
        result=get(path,query,min(timeout,remaining))
        if time.monotonic()-start>=10: raise Unavailable('fulfillment deadline')
        return result
    path='/v1/checkout/sessions/'+session
    try:
        s=bounded(path,{},2)
        check(s,object='checkout.session',id=session,livemode=False,mode='subscription',status='complete',payment_status='paid',customer=customer,subscription=subscription,currency='usd',amount_subtotal=1900,amount_total=1900)
        check(s['total_details'],amount_discount=0,amount_shipping=0,amount_tax=0)
        invoice=ident(s['invoice'],'in_')
        item=one(bounded(path+'/line_items',{'limit':2},2))
        check(item,object='item',quantity=1,currency='usd',amount_discount=0,amount_tax=0,amount_subtotal=1900,amount_total=1900)
        check(item['price'],id=price,product=product,livemode=False,currency='usd',unit_amount=1900,type='recurring')
        check(item['price']['recurring'],interval='month',interval_count=1,usage_type='licensed')
        evidence=StripeLookup(bounded,price,product,clock=registry.clock)(customer,subscription)
        if evidence.invoice_id!=invoice: raise Denied()
        return registry.issue(customer,subscription,ttl)
    except (KeyError,TypeError,IndexError,ValueError):
        raise Denied() from None


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ('db','session','customer','subscription','price','product','stripe-version','output'):
        p.add_argument('--'+flag,required=True)
    p.add_argument('--ttl',type=int,default=86400)
    add_registry_flags(p)
    a=p.parse_args(argv)
    try:
        key=os.environ.get('AEVRIX_STRIPE_TEST_KEY','')
        if not re.fullmatch(r'rk_test_[A-Za-z0-9_]+',key): raise Denied()
        store=open_registry(a.db,a.audit_key,a.audit_checkpoint)
        get=StripeTestGET(key,a.stripe_version)
        save_invitation(a.output,lambda:fulfill(get,store,a.session,a.customer,a.subscription,a.price,a.product,a.ttl))
    except Exception:
        print('Checkout fulfillment denied or unavailable.',file=sys.stderr)
        return 3
    print('Sandbox invitation saved privately.'); return 0

if __name__=='__main__':sys.exit(main())
