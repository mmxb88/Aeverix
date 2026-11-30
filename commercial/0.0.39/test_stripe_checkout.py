import copy
import json
import unittest
import urllib.parse
from unittest.mock import MagicMock, patch

from server.beta import Denied
from server.checkout_binding import CreateIntent
from server.stripe_money_policy import checkout_total
from server.stripe_live_create import PRODUCT, PRICE, StripeLiveCheckoutCreate
from server.stripe_checkout import CheckoutUnavailable, StripeLiveCheckoutRead, StripeSandboxCheckout


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.intent=CreateIntent('a'*64,'cus_A','price_A','prod_A',2000003600)
        self.session=dict(id='cs_test_A',object='checkout.session',livemode=False,mode='subscription',
                          status='open',customer='cus_A',client_reference_id=self.intent.nonce,
                          expires_at=self.intent.expires_at, invoice=None, subscription=None,
                          url='https://checkout.stripe.com/c/pay/cs_test_A#Opaque%2Fhandoff',
                          customer_details=dict(email='not-returned@example.invalid'))
        self.item=dict(object='item',quantity=1,currency='usd',amount_subtotal=1900,amount_total=1900,
           amount_discount=0,amount_tax=0,
           price=dict(id='price_A',product='prod_A',livemode=False,currency='usd',unit_amount=1900,
           type='recurring',recurring=dict(interval='month',interval_count=1,usage_type='licensed')))
        self.listing=dict(object='list',has_more=False,data=[self.item],
                          url='/v1/checkout/sessions/cs_test_A/line_items')
        self.kw=dict(key='rk_test_fixture',return_origin='https://sandbox.example.invalid',
                     price='price_A',product='prod_A')
        self.redirect=None; self.status=200; self.response_bytes=None
        self.response_extra=None
        p=patch('server.stripe_checkout.urllib.request.build_opener')
        self.opener=p.start().return_value
        self.addCleanup(p.stop)
        self.opener.open.side_effect=self.reply

    def reply(self, req, timeout):
        self.calls.append(req)
        self.assertEqual(timeout,2)
        result=MagicMock()
        response=result.__enter__.return_value
        response.status=self.status
        response.geturl.return_value=self.redirect or req.full_url
        raw=self.listing if '/line_items?' in req.full_url else self.session
        response.read.return_value=self.response_bytes or json.dumps(raw).encode()
        return result

    def test_sandbox_disabled_by_default_and_no_live_create(self):
        sandbox=StripeSandboxCheckout(**self.kw)
        with self.assertRaises(Denied): sandbox.create(self.intent)
        live=StripeLiveCheckoutRead(key='rk_live_fixture',price='price_A',product='prod_A')
        self.assertFalse(hasattr(live,'create'))
        with self.assertRaises(Denied): live._request('/v1/checkout/sessions',form={},idempotency='a'*64)
        with self.assertRaises(ValueError): StripeSandboxCheckout(**dict(self.kw,key='rk_live_fixture'))
        with self.assertRaises(ValueError): StripeLiveCheckoutRead(key='rk_test_fixture',price='price_A',product='prod_A')
        self.assertEqual(self.calls,[])

    def test_test_tax_checkout_explicit_wire_and_no_sensitive_projection(self):
        with self.assertRaises(ValueError):
            StripeSandboxCheckout(**self.kw,test_tax_checkout='true')
        with self.assertRaises(TypeError):
            StripeLiveCheckoutRead(key='rk_live_fixture',price='price_A',
                                   product='prod_A',test_tax_checkout=True)
        restricted=StripeSandboxCheckout(**self.kw,test_tax_checkout=True)
        with self.assertRaises(Denied):
            restricted.create(self.intent)
        self.assertEqual(self.calls,[])
        sandbox=StripeSandboxCheckout(**self.kw,allow_create=True,test_tax_checkout=True)
        self.session.update(automatic_tax={'enabled':True},tax_id_collection={'enabled':True},
                            billing_address_collection='required')
        result=sandbox.create(self.intent)
        self.assertEqual(result,sandbox.handoff('cs_test_A'))
        self.assertNotIn('customer_details',result)
        params=dict(urllib.parse.parse_qsl(self.calls[0].data.decode('ascii')))
        for key,value in {
            'automatic_tax[enabled]':'true','billing_address_collection':'required',
            'customer_update[address]':'auto','tax_id_collection[enabled]':'true',
            'tax_id_collection[required]':'never','customer_update[name]':'auto',
        }.items():
            self.assertEqual(params[key],value)
        self.assertRegex(params['integration_identifier'], r'^aevrix-sandbox-tax-[a-z]{8}$')
        self.assertNotIn('shipping_address_collection',params)
        self.assertNotIn('payment_method_types',params)

    def test_test_tax_checkout_refuses_handoff_if_provider_drops_settings(self):
        sandbox=StripeSandboxCheckout(**self.kw,allow_create=True,test_tax_checkout=True)
        expected=dict(automatic_tax={'enabled':True},tax_id_collection={'enabled':True},
                      billing_address_collection='required')
        for key,value in [('automatic_tax',{'enabled':1}),('tax_id_collection',None),
                          ('billing_address_collection','auto')]:
            with self.subTest(key=key):
                self.session.update(expected)
                self.session[key]=value
                with self.assertRaises(Denied):
                    sandbox.create(self.intent)
                with self.assertRaises(Denied):
                    sandbox.handoff('cs_test_A')

    def test_fixed_wire_and_stable_retry(self):
        sandbox=StripeSandboxCheckout(**self.kw,allow_create=True)
        a,b=sandbox.create(self.intent),sandbox.create(self.intent)
        self.assertEqual(a,b)
        self.assertIn('handoff_url',a)
        self.assertNotIn('customer_details',a)
        x,y=self.calls
        self.assertEqual(x.get_method(),'POST')
        self.assertEqual(x.full_url,'https://api.stripe.com/v1/checkout/sessions')
        h=dict((k.lower(),v) for k,v in x.header_items())
        self.assertEqual(h['idempotency-key'],self.intent.nonce)
        self.assertEqual(h['stripe-version'],'2026-11-18.endive')
        self.assertNotIn('stripe-account',h)
        self.assertEqual(x.data,y.data)
        self.assertEqual(x.header_items(),y.header_items())
        params=dict(urllib.parse.parse_qsl(x.data.decode('ascii')))
        self.assertEqual(params,{'mode':'subscription','customer':'cus_A',
          'client_reference_id':self.intent.nonce,'expires_at':'2000003600',
          'line_items[0][price]':'price_A','line_items[0][quantity]':'1',
          'success_url':'https://sandbox.example.invalid/billing/checkout/complete',
          'cancel_url':'https://sandbox.example.invalid/billing/checkout/canceled',
          'metadata[project]':'aevrix','metadata[price_id]':'price_A',
          'subscription_data[metadata][project]':'aevrix','subscription_data[metadata][price_id]':'price_A'})

    def test_declines_client_form_or_foreign_policy(self):
        sandbox=StripeSandboxCheckout(**self.kw,allow_create=True)
        invalid=[self.intent.__dict__,CreateIntent('z'*64,'cus_A','price_A','prod_A',2000003600),
                 CreateIntent('a'*64,'cus_A','price_B','prod_A',2000003600)]
        for v in invalid:
            with self.assertRaises(Denied): sandbox.create(v)
        self.assertEqual(self.calls,[])

    def test_authoritative_reads_are_get_and_strip_unneeded_fields(self):
        sandbox=StripeSandboxCheckout(**self.kw)
        result=sandbox.read('cs_test_A')
        self.assertNotIn('customer_details',result)
        self.assertNotIn('url',result)
        self.assertEqual(sandbox.line_items('cs_test_A')['data'][0]['price']['id'],'price_A')
        self.assertEqual([x.get_method() for x in self.calls],['GET','GET'])
        self.assertEqual([u.full_url for u in self.calls],[
             'https://api.stripe.com/v1/checkout/sessions/cs_test_A',
             'https://api.stripe.com/v1/checkout/sessions/cs_test_A/line_items?limit=2'])
        self.assertTrue(all('idempotency-key' not in dict((k.lower(),v) for k,v in x.header_items()) for x in self.calls))

    def test_mode_foreign_key_ids_and_provider_shape_refuse(self):
        r=StripeLiveCheckoutRead(key='rk_live_fixture',price='price_A',product='prod_A')
        for session in ('cs_test_A','cs_live_A?expand[]=customer','cs_live_A/line_items'):
            with self.assertRaises(Denied): r.read(session)
        self.assertEqual(self.calls,[])
        self.session.update(id='cs_live_A',livemode=True)
        self.assertTrue(r.read('cs_live_A')['livemode'])
        self.session['livemode']=False
        with self.assertRaises(Denied): r.read('cs_live_A')
        self.session['livemode']=True
        self.session['customer']={'id':'cus_A','email':'not-returned'}
        with self.assertRaises(Denied): r.read('cs_live_A')

    def test_provider_hosted_g_alias_requires_exact_session(self):
        sandbox=StripeSandboxCheckout(**self.kw,allow_create=True)
        self.session['url']='https://checkout.stripe.com/g/pay/cs_test_A#Opaque%2Fhandoff'
        self.assertEqual(sandbox.create(self.intent)['handoff_url'],self.session['url'])
        self.assertEqual(sandbox.handoff('cs_test_A')['handoff_url'],self.session['url'])
        for url in ('https://checkout.stripe.com/g/pay/cs_test_B#other',
                    'https://checkout.stripe.com/x/pay/cs_test_A#other',
                    'https://checkout.stripe.com.evil.invalid/g/pay/cs_test_A#other'):
            self.session['url']=url
            with self.assertRaises(Denied): sandbox.handoff('cs_test_A')

    def test_reject_redirect_bad_urls_and_duplicate_json_without_leaks(self):
        sandbox=StripeSandboxCheckout(**self.kw,allow_create=True)
        for url in (None,'https://stripe.example.invalid/c/pay/cs_test_A#opaque',
                   'https://checkout.stripe.com/c/pay/cs_test_B#opaque',
                   'https://checkout.stripe.com/c/pay/cs_test_A#opaque\n'):
            self.session['url']=url
            with self.assertRaises(Denied): sandbox.create(self.intent)
        self.redirect='https://stripe.invalid'
        with self.assertRaisesRegex(CheckoutUnavailable,'provider request unsuccessful'):
            sandbox.read('cs_test_A')
        self.redirect=None
        self.response_bytes=b'{"id":"sensitive_fiction","id":"duplicate"}'
        with self.assertRaisesRegex(CheckoutUnavailable,'provider request unsuccessful') as err:
            sandbox.read('cs_test_A')
        self.assertNotIn('sensitive_fiction',str(err.exception))

    def test_reject_line_pagination_wrong_list_path_prices_and_modes(self):
        sandbox=StripeSandboxCheckout(**self.kw)
        old=copy.deepcopy(self.listing)
        for k,v in (('has_more',True),('url','/v1/checkout/sessions/cs_test_B/line_items'),
                    ('data',[self.item,self.item])):
            self.listing=dict(old,**{k:v})
            with self.assertRaises(Denied): sandbox.line_items('cs_test_A')
        for k,v in (('id','price_B'),('unit_amount',True),('livemode',True),('product','prod_B')):
            self.listing=copy.deepcopy(old)
            self.listing['data'][0]['price'][k]=v
            with self.assertRaises(Denied): sandbox.line_items('cs_test_A')

    def test_taxed_live_checkout_readback_reaches_money_policy(self):
        session='cs_live_A'
        self.session.update(id=session,livemode=True,status='complete',payment_status='paid',
            currency='usd',amount_subtotal=1900,amount_total=2185,
            automatic_tax={'enabled':True,'status':'complete','liability':'not-returned'},
            total_details={'amount_discount':0,'amount_shipping':0,'amount_tax':285})
        self.listing['url']='/v1/checkout/sessions/'+session+'/line_items'
        self.item.update(amount_tax=285,amount_total=2185)
        self.item['price'].update(livemode=True,tax_behavior='unspecified')
        live=StripeLiveCheckoutRead(key='rk_live_fixture',price='price_A',product='prod_A')
        payload=live.read(session)
        item=live.line_items(session)['data'][0]
        self.assertEqual(payload['automatic_tax'],{'enabled':True,'status':'complete'})
        self.assertEqual(item['price']['tax_behavior'],'unspecified')
        self.assertEqual(checkout_total(payload,item,1900,live=True),2185)
        self.assertEqual([r.get_method() for r in self.calls],['GET','GET'])
        self.session['automatic_tax']['status']='requires_location_inputs'
        with self.assertRaises(Denied):
            checkout_total(live.read(session),item,1900,live=True)
        self.session['automatic_tax']['enabled']=1
        with self.assertRaises(Denied): live.read(session)
        self.item['amount_total']=2184
        with self.assertRaises(Denied): live.line_items(session)

    def test_explicit_gate_required_before_any_live_checkout_post(self):
        kwargs=dict(key='rk_live_fixture',return_origin='https://app.example.invalid')
        intent=CreateIntent('a'*64,'cus_A',PRICE,PRODUCT,2000003600)
        for options in ({'permit':lambda i:True}, {'enabled':True,'permit':lambda i:False},
                        {'enabled':True,'permit':lambda i:1}):
            with self.assertRaises(Denied):
                StripeLiveCheckoutCreate(**kwargs,**options).create(intent)
        with self.assertRaises(Denied):
            StripeLiveCheckoutCreate(**kwargs,enabled=True,permit=lambda i:True).create(self.intent)
        self.assertEqual(self.calls,[])

    def test_live_checkout_post_exact_and_retry_is_idempotent(self):
        intent=CreateIntent('a'*64,'cus_A',PRICE,PRODUCT,2000003600)
        self.session.update(id='cs_live_A',livemode=True,payment_status='unpaid',
            currency='usd',amount_subtotal=1900,
            url='https://checkout.stripe.com/c/pay/cs_live_A#Opaque',
            automatic_tax={'enabled':True,'status':'requires_location_inputs'},
            tax_id_collection={'enabled':True},billing_address_collection='required')
        live=StripeLiveCheckoutCreate(key='rk_live_fixture',return_origin='https://app.example.invalid',
            enabled=True,permit=lambda i:i==intent)
        self.assertEqual(live.create(intent),live.create(intent))
        self.assertEqual(len(self.calls),2)
        req=self.calls[0]
        self.assertEqual(req.get_method(),'POST')
        self.assertEqual(req.full_url,'https://api.stripe.com/v1/checkout/sessions')
        self.assertEqual(req.get_header('Idempotency-key'),'a'*64)
        fields=urllib.parse.parse_qs(req.data.decode())
        self.assertEqual(fields['line_items[0][price]'],[PRICE])
        self.assertEqual(fields['automatic_tax[enabled]'],['true'])
        self.assertEqual(fields['customer'],['cus_A'])
        self.assertNotIn('shipping_address_collection[allowed_countries][0]',fields)
        self.session['url']='https://checkout.stripe.com.example.invalid/c/pay/cs_live_A#Opaque'
        with self.assertRaises(Denied): live.create(intent)

    def test_taxed_sandbox_adapter_remains_refused(self):
        self.item.update(amount_tax=285,amount_total=2185)
        with self.assertRaises(Denied):
            StripeSandboxCheckout(**self.kw).line_items('cs_test_A')

    def test_exact_aevrix_custom_product_ids_in_each_mode(self):
        for live, product in [(False,'prod_aevrix_professional_sandbox'),
                              (True,'prod_aevrix_professional')]:
            with self.subTest(livemode=live):
                mode='live' if live else 'test'
                session='cs_'+mode+'_A'
                self.session.update(id=session,livemode=live)
                self.listing['url']='/v1/checkout/sessions/'+session+'/line_items'
                self.item['price'].update(product=product,livemode=live)
                args=dict(key='rk_'+mode+'_fixture',price='price_A',product=product)
                adapter=(StripeLiveCheckoutRead(**args) if live else
                         StripeSandboxCheckout(**args,return_origin='https://sandbox.example.invalid'))
                self.assertEqual(adapter.read(session)['livemode'],live)
                self.assertEqual(adapter.line_items(session)['data'][0]['price']['product'],product)
                self.item['price']['product']='prod_other'
                with self.assertRaises(Denied): adapter.line_items(session)
                with self.assertRaises(Denied): adapter.read(session+'_reject')
        for product in ['prod_', 'prod_bad/slash', 'prod_bad?param', 'prod_'+'a'*124]:
            with self.assertRaises(ValueError):
                StripeLiveCheckoutRead(key='rk_live_fixture',price='price_A',product=product)
