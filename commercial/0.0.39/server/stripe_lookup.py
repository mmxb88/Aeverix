"""Strict single-item/single-card-payment sandbox adapter. No live mode or writes."""
import json
import re
import time
import urllib.request
import urllib.parse
from .beta import Evidence, Denied
from .stripe_money_policy import invoice_total
from license_guard import ref

class Unavailable(Exception): pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise Unavailable('Stripe redirect refused')

class StripeTestGET:
    def __init__(self,key,version='2026-09-30.preview'):
        if not isinstance(key,str) or not re.fullmatch(r'(?:sk|rk)_test_[A-Za-z0-9_]+',key):
            raise ValueError('test credential required')
        if not re.fullmatch(r'20[0-9]{2}-[0-9]{2}-[0-9]{2}\.[a-z]+',version):
            raise ValueError('explicit API version required')
        self._key=key; self.version=version
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def __call__(self,path,query,timeout):
        if not re.fullmatch(r'/v1/(?:subscriptions/sub_[A-Za-z0-9]+|invoices/in_[A-Za-z0-9]+|invoice_payments|payment_intents/pi_[A-Za-z0-9]+|charges/ch_[A-Za-z0-9]+|checkout/sessions/cs_test_[A-Za-z0-9]+(?:/line_items)?)',path):
            raise Unavailable('invalid API path')
        url='https://api.stripe.com'+path+('?' + urllib.parse.urlencode(query) if query else '')
        req=urllib.request.Request(url,headers={'Authorization':'Bearer '+self._key,'Stripe-Version':self.version,'Accept':'application/json'},method='GET')
        try:
            with self.opener.open(req,timeout=timeout) as r:
                if r.status!=200: raise Unavailable('Stripe response refused')
                raw=r.read(1024*1024+1)
                if len(raw)>1024*1024: raise Unavailable('Stripe response too large')
                return json.loads(raw)
        except Exception:
            raise Unavailable('Stripe lookup failed') from None

def check(obj,**fields):
    if not isinstance(obj,dict) or any(k not in obj or type(obj[k]) is not type(v) or obj[k]!=v for k,v in fields.items()): raise Denied()

def one(obj):
    check(obj,object='list',has_more=False)
    data=obj.get('data')
    if not isinstance(data,list) or len(data)!=1 or not isinstance(data[0],dict): raise Denied()
    if 'total_count' in obj: check(obj,total_count=1)
    return data[0]

def ident(value,prefix):
    if not ref(value,prefix): raise Denied()
    return value

class StripeLookup:
    def __init__(self,get,price,product,amount=1900,currency='usd',clock=None):
        if not callable(get) or not ref(price,'price_') or not ref(product,'prod_') or type(amount) is not int or amount<=0 or not re.fullmatch('[a-z]{3}',currency): raise ValueError('invalid policy')
        self.get=get;self.price=price;self.product=product;self.amount=amount;self.currency=currency;self.clock=clock or (lambda:int(time.time()))
    def __call__(self,customer,subscription):
        return self._evaluate(customer, subscription, live_mode=False)

    def _evaluate(self, customer, subscription, *, live_mode):
        if type(live_mode) is not bool: raise Denied()
        ident(customer,'cus_');ident(subscription,'sub_');start=time.monotonic(); observed=self.clock()
        def get(path,query=None):
            remaining=5-(time.monotonic()-start)
            if remaining<=0: raise Unavailable('lookup deadline')
            result=self.get(path,query or {},min(remaining,2))
            if time.monotonic()-start>5: raise Unavailable('lookup deadline')
            return result
        a=self.amount;cur=self.currency
        try:
            s=get('/v1/subscriptions/'+subscription)
            check(s,object='subscription',id=subscription,customer=customer,livemode=live_mode,status='active',pause_collection=None,collection_method='charge_automatically',currency=cur)
            item=one(s['items']); sid=ident(item['id'],'si_')
            check(item,object='subscription_item',subscription=subscription,quantity=1)
            check(item['price'],id=self.price,product=self.product,livemode=live_mode,unit_amount=a,currency=cur,type='recurring')
            check(item['price']['recurring'],interval='month',interval_count=1,usage_type='licensed')
            begin,end=item['current_period_start'],item['current_period_end']
            if type(begin) is not int or type(end) is not int or not 0<begin<=observed<end<=2**63-1: raise Denied()
            iid=ident(s['latest_invoice'],'in_');i=get('/v1/invoices/'+iid)
            check(i,object='invoice',id=iid,customer=customer,livemode=live_mode,status='paid',currency=cur,amount_remaining=0,post_payment_credit_notes_amount=0,pre_payment_credit_notes_amount=0)
            check(i['parent'],type='subscription_details');check(i['parent']['subscription_details'],subscription=subscription)
            line=one(i['lines']);check(line,object='line_item',invoice=iid,livemode=live_mode,amount=a,currency=cur,quantity=1,discount_amounts=[],pretax_credit_amounts=[])
            gross=invoice_total(i,line,item['price'],a,live=live_mode)
            check(i,amount_paid=gross,amount_due=gross,total=gross)
            check(line['parent'],type='subscription_item_details');check(line['parent']['subscription_item_details'],subscription=subscription,subscription_item=sid,proration=False)
            check(line['pricing'],type='price_details');check(line['pricing']['price_details'],price=self.price,product=self.product)
            check(line['period'],start=begin,end=end)
            p=one(get('/v1/invoice_payments',{'invoice':iid,'limit':2}))
            check(p,object='invoice_payment',invoice=iid,livemode=live_mode,status='paid',currency=cur,amount_paid=gross,amount_requested=gross)
            check(p['payment'],type='payment_intent');pid=ident(p['payment']['payment_intent'],'pi_')
            pi=get('/v1/payment_intents/'+pid);check(pi,object='payment_intent',id=pid,customer=customer,livemode=live_mode,status='succeeded',amount=gross,amount_received=gross,currency=cur)
            cid=ident(pi['latest_charge'],'ch_');ch=get('/v1/charges/'+cid)
            check(ch,object='charge',id=cid,customer=customer,payment_intent=pid,livemode=live_mode,status='succeeded',paid=True,captured=True,amount=gross,amount_captured=gross,currency=cur,amount_refunded=0,refunded=False,disputed=False,dispute=None)
            check(ch['payment_method_details'],type='card')
            return Evidence(customer,subscription,iid,self.price,live_mode,True,True,True,False,False,begin,end,observed)
        except (KeyError,TypeError,ValueError,IndexError): raise Denied() from None
