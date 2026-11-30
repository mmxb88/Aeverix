import io
import json
from unittest import TestCase
from unittest.mock import patch
import urllib.error
import urllib.parse

from server.live_key_probe import BODY_MAX, KEY, PATHS, run
from server.live_render_runtime import SERVICE
from server.live_transport import LiveUnavailable


class Reply(io.BytesIO):
    status=200


class Wire:
    def __init__(self):
        self.requests=[]
        self.responses={}
    def open(self,req,timeout):
        self.requests.append((req,timeout))
        path=urllib.parse.urlsplit(req.full_url).path
        data=self.responses.get(path,{'object':'list','url':path,'has_more':False,'data':[]})
        if isinstance(data,Exception): raise data
        return Reply(data if isinstance(data, bytes) else json.dumps(data).encode())


class KeyProbeTests(TestCase):
    def setUp(self):
        self.env={'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':SERVICE,
                  'AEVRIX_PRIVATE_MODE':'live-read-probe',KEY:'rk_live_'+'u'*32}
        self.wire=Wire()

    def test_six_immutable_https_gets_and_no_customer_objects_requested(self):
        result=run(self.env,_opener=self.wire)
        self.assertTrue(result['all_six_read_routes_authorized'])
        self.assertEqual(result['stripe_writes'],0)
        self.assertEqual(list(result['routes']),list(PATHS))
        for request, timeout in self.wire.requests:
            url=urllib.parse.urlsplit(request.full_url)
            self.assertEqual((url.scheme,url.netloc,request.method,request.data),('https','api.stripe.com','GET',None))
            self.assertEqual(urllib.parse.parse_qs(url.query),
                             {'created[gte]':['1'],'created[lte]':['1'],'limit':['1']})
            self.assertTrue(0<timeout<=3)

    def test_refuses_other_environment_or_unexpected_keys_before_network(self):
        for case in ({KEY:'rk_test_'+'1'*32},{KEY:'sk_live_'+'2'*32},{'RENDER_SERVICE_TYPE':'web'},
                     {'RENDER_SERVICE_ID':'another'},{'AEVRIX_PRIVATE_MODE':'sandbox'},
                     {'AEVRIX_SANDBOX_OPTION':'1'},{'STRIPE_KEY':'synthetic'},{'AEVRIX_LIVE_WEBHOOK_SECRET':'synthetic'}):
            with self.subTest(names=list(case)), self.assertRaises(ValueError):
                run(dict(self.env,**case),_opener=self.wire)
        self.assertFalse(self.wire.requests)

    def test_errors_discards_unexpected_responses_and_never_prints_error_bodies(self):
        private='unique-synthetic-customer-detail'
        self.wire.responses[PATHS[0]]=urllib.error.HTTPError('https://api.stripe.com',403,private,{},io.BytesIO(private.encode()))
        self.wire.responses[PATHS[1]]={'object':'list','url':PATHS[1],'has_more':False,'data':[private]}
        self.wire.responses[PATHS[2]]=b'x'*(BODY_MAX+1)
        result=run(self.env,_opener=self.wire)
        self.assertFalse(result['all_six_read_routes_authorized'])
        self.assertNotIn(private,str(result))
        self.assertEqual(tuple(result['routes'].values())[:3],
                         (403,'nonempty_or_unexpected_response','bounded_response_refused'))

    def test_default_client_disallows_proxy_and_redirect(self):
        with patch('server.live_key_probe.urllib.request.build_opener',return_value=self.wire) as builder:
            self.assertTrue(run(self.env)['all_six_read_routes_authorized'])
        proxy,redirect=builder.call_args.args
        self.assertEqual(proxy.proxies,{})
        with self.assertRaises(LiveUnavailable):
            redirect.redirect_request(None,None,302,None,None,'https://example.invalid')
