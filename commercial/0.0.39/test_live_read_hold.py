import http.client
import threading
from unittest import TestCase
from unittest.mock import patch

from server.live_key_probe import KEY
from server.live_private_start import DISCOVERY
from server.live_read_hold import HoldHandler, HoldServer, service_settings
from server.live_render_runtime import SERVICE


class ReadHoldTests(TestCase):
    def test_real_private_hold_http_has_only_health_and_returns_empty(self):
        with HoldServer(('127.0.0.1',0),HoldHandler) as server:
            thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.02},daemon=True)
            thread.start()
            try:
                for method,path,wanted in (
                    ('GET','/healthz',200),('HEAD','/healthz',200),('POST','/healthz',503),
                    ('POST','/v1/live/checkout',503),('POST','/v1/stripe/live/webhook',503),
                    ('GET','/v1/live/license',503),('GET','/v1/live/download',503),
                    ('GET','/healthz?extra=1',503)):
                    with self.subTest(method=method,path=path):
                        c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
                        try:
                            c.request(method,path)
                            r=c.getresponse()
                            self.assertEqual((r.status,r.read(),r.getheader('Cache-Control')),
                                             (wanted,b'','no-store'))
                        finally:c.close()
            finally:
                server.shutdown()
                thread.join(2)

    def test_hard_environment_gate_before_network_and_optional_key(self):
        env={'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':SERVICE,
             'RENDER_DISCOVERY_SERVICE':DISCOVERY,'AEVRIX_PRIVATE_MODE':'live-read-probe',
             'PORT':'10000'}
        with patch('server.live_read_hold.private_address',return_value='10.1.2.3') as get:
            for wrong in ({'RENDER_SERVICE_TYPE':'web'},{'AEVRIX_PRIVATE_MODE':'sandbox'},
                         {'AEVRIX_SANDBOX_OIDC_CLIENT_SECRET':'sentinel'},
                         {'AEVRIX_LIVE_WEBHOOK_SECRET':'sentinel'},
                         {KEY:'sk_live_'+'q'*32},{KEY:'rk_test_'+'r'*32},{'PORT':'999999'}):
                with self.subTest(keys=list(wrong)),self.assertRaises(ValueError):
                    service_settings(dict(env,**wrong))
            get.assert_not_called()
            self.assertEqual(service_settings(env),('10.1.2.3',10000))
            self.assertEqual(service_settings(dict(env,**{KEY:'rk_live_'+'q'*32})),('10.1.2.3',10000))
