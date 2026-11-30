import base64
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
import os
import socket
import subprocess
import sys
from unittest import TestCase

from server.render_ingress_rehearsal import Closed, FIELDS, HEALTH, PUBLIC, build
from server.live_webhook_http import PATH
import test_live_private_start as fixture
from test_live_webhooks import NOW

ENV = dict(RENDER='true', RENDER_SERVICE_TYPE='web', RENDER_SERVICE_ID='srv-dc6deal6e07s73dk4lhg',
           RENDER_EXTERNAL_HOSTNAME=PUBLIC, RENDER_EXTERNAL_URL='https://'+PUBLIC)

class RenderIngressBootTests(TestCase):
    def setUp(self):
        f=fixture.LivePrivateStartTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.good=dict(ENV,**dict(zip(FIELDS,(
            'synthetic-one',str(NOW+30),'1'*64,base64.b64encode(f.pem).decode(),sha256(f.pem).hexdigest(),fixture.GRANT))))

    def test_arm_only_exact_fixture_on_exact_host(self):
        self.assertTrue(build(self.good, clock=lambda:NOW)[2])
        for key,value in (('RENDER_SERVICE_ID','other'),('RENDER_EXTERNAL_URL','http://'+PUBLIC),('PORT','80')):
            wrong=dict(self.good,**{key:value})
            with self.assertRaises(ValueError):
                build(wrong,clock=lambda:NOW)

    def test_absent_partial_mixed_or_expired_config_remains_closed(self):
        cases=[ENV,dict(self.good,STRIPE_SECRET_KEY='test-only-marker'),
               dict(self.good,AEVRIX_LIVE_STRIPE_READ_KEY=''),
               dict(self.good,**{FIELDS[0]:'wrong'}),
               dict(self.good,**{FIELDS[1]:str(NOW)}),
               dict(self.good,**{FIELDS[3]:'not-base64'})]
        for key in FIELDS:
            cases.append({k:v for k,v in self.good.items() if k!=key})
        for env in cases:
            self.assertEqual(build(env,clock=lambda:NOW),(10000,Closed,False))

    def test_stdio_start_without_site_packages_preserves_closed_http_contract(self):
        with closing(socket.socket()) as reserve:
            reserve.bind(('127.0.0.1',0))
            port=reserve.getsockname()[1]
        env=dict(ENV,PORT=str(port),PATH=os.environ.get('PATH',''))
        child=subprocess.Popen([sys.executable,'-S','-B','-m','server.render_ingress_rehearsal'],env=env,
               stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(),'AEVRIX rehearsal: closed')
            for method,path,status,body in [('GET','/healthz',200,HEALTH),
                    ('POST',PATH,503,b''),('POST','/v1/live/checkout',503,b''),
                    ('GET','/v1/live/download',503,b'')]:
                with closing(HTTPConnection('127.0.0.1',port,timeout=2)) as conn:
                    conn.request(method,path,headers={'Host':PUBLIC})
                    with conn.getresponse() as res:
                        self.assertEqual((res.status,res.read()),(status,body))
                        self.assertEqual(res.headers['Cache-Control'],'no-store')
        finally:
            child.terminate()
            child.communicate(timeout=5)
