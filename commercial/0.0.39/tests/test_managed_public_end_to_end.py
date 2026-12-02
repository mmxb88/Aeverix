"""No provider traffic: only the Stripe transport and Google token issuer use fixtures."""
from hashlib import sha256
import hmac
import io
import json
import sqlite3
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlparse, parse_qs

from server import live_google_identity as ids, live_render_runtime as rt
from server.live_buyer_identity import VerifiedSubject, MARKER
from server.live_managed_public import initialize_public_enrollment
from server.live_oidc_http import SESSION, FORM
from server.live_oidc_flow import COOKIE
from server.live_webhook_http import PATH
from server.stripe_checkout import StripeLiveCheckoutRead
from server.stripe_managed_checkout_request import MODE
from server.stripe_managed_checkout_retrieve import TASKORA_LIVE
import test_managed_integration_no_payment as fixtures


class PublicManagedFlow(unittest.TestCase):
    setUp = fixtures.ManagedStartupTests.setUp
    private_stores = fixtures.ManagedStartupTests.private_stores

    def test_public_registration_checkout_receipt_license_and_zip(self):
        self.private_stores()
        pref = rt.PREFIX
        config = {k:v for k,v in self.config.items() if k != pref+'MANAGED_COHORT_JSON'}
        config.update({pref+'MANAGED_PUBLIC':'1',pref+'MANAGED_CUSTOMER_WRITE_KEY':'rk_'+'live_'+'customer_fixture'})
        initialize_public_enrollment({**self.env,pref+'MANAGED_PUBLIC_INIT':'1'},state=self.root)
        app = rt.compose(config,source=self.source,state=self.root)
        flow = app.browser.signin.flow
        portal = ids.protect_private(app.managed_identity,ids.identity_grant(self.env['AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT']),form_post=True,managed=True)
        buyer_id, sid, sub, inv, pi, ch = ('cus_Public','cs_live_Public','sub_Public','in_Public','pi_Public','ch_Public')
        now = int(time.time())
        metadata = {'project':'aevrix','price_id':rt.PRICE,'billing_mode':MODE}
        manage = {'enabled':True}
        amount=2185
        price=dict(object='price',id=rt.PRICE,product=rt.PRODUCT,livemode=True,unit_amount=1900,
                   currency='usd',type='recurring',recurring=dict(interval='month',interval_count=1,usage_type='licensed'))
        charge=dict(object='charge',id=ch,payment_intent=pi,customer=buyer_id,livemode=True,currency='usd',
                    status='succeeded',paid=True,captured=True,amount=amount,amount_captured=amount,
                    amount_refunded=0,refunded=False,disputed=False)
        def one(x):
            return dict(object='list',has_more=False,data=[x])
        provider = {'settled':False,'customer':None,'session':None,'writes':[]}
        def stripe(adapter,route,*,form,idempotency):
            if route=='/v1/account':
                return dict(object='account',id=TASKORA_LIVE)
            if route=='/v1/customers':
                self.assertEqual(adapter._key,config[pref+'MANAGED_CUSTOMER_WRITE_KEY'])
                self.assertRegex(idempotency,r'^[0-9a-f]{64}$')
                provider['writes'].append('customer')
                provider['customer']=dict(object='customer',id=buyer_id,livemode=True,
                    metadata={MARKER:form['metadata['+MARKER+']'],'project':'aevrix'})
                return provider['customer']
            if route=='/v1/customers/'+buyer_id:
                self.assertEqual(adapter._key,config[pref+'STRIPE_READ_KEY'])
                return provider['customer']
            if route=='/v1/checkout/sessions':
                self.assertEqual(adapter._key,config[pref+'MANAGED_WRITE_KEY'])
                self.assertEqual((form['customer'],form['managed_payments[enabled]'],form['line_items[0][price]']),(buyer_id,'true',rt.PRICE))
                self.assertEqual(form['client_reference_id'],idempotency)
                provider['writes'].append('session')
                provider['session']=dict(id=sid,object='checkout.session',livemode=True,mode='subscription',
                    managed_payments=manage,customer=buyer_id,client_reference_id=idempotency,
                    expires_at=form['expires_at'],metadata=metadata,status='open',payment_status='unpaid',
                    currency='usd',payment_link=None,invoice=None,subscription=None,amount_subtotal=1900,
                    amount_total=1900,url='https://checkout.stripe.com/c/pay/'+sid+'#synthetic',
                    line_items=one(dict(object='item',amount_subtotal=1900,quantity=1,currency='usd',price=price)))
                return provider['session']
            self.assertEqual(adapter._key,config[pref+'STRIPE_READ_KEY'])
            if route.startswith('/v1/checkout/sessions/'+sid+'?'):
                row=provider['session']
                if not provider['settled']:
                    return row
                item=dict(row['line_items']['data'][0],amount_total=amount,amount_discount=0,amount_tax=285)
                return dict(row,status='complete',payment_status='paid',invoice=inv,subscription=sub,
                            amount_total=amount,line_items=one(item),
                            total_details=dict(amount_discount=0,amount_shipping=0,amount_tax=285))
            if route=='/v1/subscriptions/'+sub:
                return dict(object='subscription',id=sub,customer=buyer_id,livemode=True,status='active',
                    collection_method='charge_automatically',currency='usd',pause_collection=None,
                    managed_payments=manage,metadata=metadata,latest_invoice=inv,
                    items=one(dict(object='subscription_item',id='si_Public',subscription=sub,quantity=1,
                                   price=price,current_period_start=now-60,current_period_end=now+86400)))
            if route=='/v1/invoices/'+inv:
                tax=[dict(tax_behavior='exclusive',amount=285)]
                line=dict(object='line_item',invoice=inv,livemode=True,amount=1900,currency='usd',quantity=1,
                    discount_amounts=[],pretax_credit_amounts=[],taxes=tax,period=dict(start=now-60,end=now+86400),
                    parent=dict(type='subscription_item_details',subscription_item_details=dict(subscription=sub,subscription_item='si_Public',proration=False)),
                    pricing=dict(type='price_details',price_details=dict(price=rt.PRICE,product=rt.PRODUCT)))
                return dict(object='invoice',id=inv,customer=buyer_id,livemode=True,status='paid',currency='usd',
                    collection_method='charge_automatically',billing_reason='subscription_create',subtotal=1900,
                    total_excluding_tax=1900,amount_shipping=0,amount_overpaid=0,starting_balance=0,
                    total_discount_amounts=[],parent=dict(type='subscription_details',subscription_details=dict(subscription=sub,metadata=metadata)),
                    total_taxes=tax,lines=one(line),total=amount,amount_due=amount,amount_paid=amount,
                    amount_remaining=0,post_payment_credit_notes_amount=0,pre_payment_credit_notes_amount=0)
            if route=='/v1/invoice_payments?invoice='+inv+'&limit=2':
                return one(dict(object='invoice_payment',id='inpay_Public',invoice=inv,livemode=True,currency='usd',
                    status='paid',amount_paid=amount,amount_requested=amount,payment=dict(type='payment_intent',payment_intent=pi)))
            if route=='/v1/payment_intents/'+pi:
                return dict(object='payment_intent',id=pi,customer=buyer_id,livemode=True,status='succeeded',
                    currency='usd',managed_payments=manage,latest_charge=ch,amount=amount,amount_received=amount)
            if route=='/v1/charges/'+ch:
                return charge
            self.fail('unexpected fixture route '+route)
        def http(call,path,method='GET',origin=None,cookie=None,body=b'',extra=None):
            env={'PATH_INFO':path,'REQUEST_METHOD':method,'HTTP_HOST':ids.PUBLIC_HOST,'wsgi.url_scheme':'https',
                 'CONTENT_LENGTH':str(len(body)),'wsgi.input':io.BytesIO(body)}
            if call is portal:
                env[ids.AUTH_ENV]=ids.identity_grant(self.env['AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT'])
            if cookie: env['HTTP_COOKIE']=cookie
            if origin: env['HTTP_ORIGIN']=origin
            if extra: env.update(extra)
            response=[]
            data=b''.join(call(env,lambda status,headers:response.append((int(status[:3]),headers))))
            return (*response[0],data)
        def login():
            code,headers,_=http(portal,ids.START)
            self.assertEqual(code,303)
            cookie=next(v for k,v in headers if k=='Set-Cookie').split(';')[0]
            state=parse_qs(urlparse(dict(headers)['Location']).query)['state'][0]
            body=urlencode(dict(state=state,code='synthetic')).encode()
            code,headers,_=http(portal,ids.RETURN,'POST',origin='https://accounts.google.com',cookie=cookie,body=body,extra={'CONTENT_TYPE':FORM})
            self.assertEqual(code,303)
            return next(v for k,v in headers if k=='Set-Cookie' and v.startswith(SESSION+'=')).split(';')[0]
        with patch.object(StripeLiveCheckoutRead,'_perform',stripe),patch.object(flow,'_exchange',return_value='fixture'),patch.object(flow.verifier,'verify',return_value=VerifiedSubject(flow.verifier.issuer,flow.verifier.audience,'public-subject')):
            cookie=login()
            self.assertEqual(provider['writes'],['customer'])
            self.assertEqual(http(portal,ids.MANAGED_CHECKOUT,'POST',origin=ids.EDGE,cookie=cookie)[0],303)
            self.assertEqual(http(portal,ids.MANAGED_CHECKOUT,'POST',origin=ids.EDGE,cookie=cookie)[0],303)
            self.assertEqual(provider['writes'],['customer','session'])
            self.assertEqual(http(portal,ids.MANAGED_LICENSE,'POST',origin=ids.EDGE,cookie=cookie)[0],403)
            provider['settled']=True
            self.assertEqual(http(portal,ids.MANAGED_LICENSE,'POST',origin=ids.EDGE,cookie=cookie)[0],403)
            payload=json.dumps(dict(object='event',id='evt_Public',type='invoice.paid',livemode=True,
                  data=dict(object=dict(object='invoice',id=inv,livemode=True,parent=dict(type='subscription_details',subscription_details=dict(metadata=metadata)))))).encode()
            digest=hmac.new(config[pref+'WEBHOOK_SECRET'].encode(),str(now).encode()+b'.'+payload,sha256).hexdigest()
            webhook=lambda signature:http(app,PATH,'POST',body=payload,extra={'CONTENT_TYPE':'application/json','HTTP_STRIPE_SIGNATURE':signature})[0]
            self.assertEqual(webhook(f't={now},v1='+'0'*64),400)
            self.assertEqual(webhook(f't={now},v1={digest}'),204)
            self.assertEqual(webhook(f't={now},v1={digest}'),204)
            code,_,data=http(portal,ids.MANAGED_LICENSE,'POST',origin=ids.EDGE,cookie=cookie)
            self.assertEqual(code,200)
            token=json.loads(data)['license']
            self.assertEqual(json.loads(data)['trust']['customer_id'],buyer_id)
            self.assertEqual(json.loads(http(portal,ids.MANAGED_LICENSE,'POST',origin=ids.EDGE,cookie=cookie)[2])['license'],token)
            code,headers,archive=http(portal,ids.MANAGED_DOWNLOAD,cookie=cookie,extra={'HTTP_X_AEVRIX_LICENSE':token})
            self.assertEqual(code,200)
            self.assertEqual(sha256(archive).hexdigest(),dict(headers)['X-Archive-SHA256'])
            self.assertEqual(http(portal,ids.MANAGED_DOWNLOAD,extra={'HTTP_X_AEVRIX_LICENSE':token})[0],401)
            charge.update(disputed=True)
            self.assertEqual(http(portal,ids.MANAGED_DOWNLOAD,cookie=cookie,extra={'HTTP_X_AEVRIX_LICENSE':token})[0],403)
        with sqlite3.connect(self.root/'receipts.sqlite') as db:
            self.assertEqual(db.execute('select count(*) from receipts').fetchone(),(1,))
