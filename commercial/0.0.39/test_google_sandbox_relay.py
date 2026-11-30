import http.client
from pathlib import Path
import ssl
import tempfile
import threading
import unittest
from unittest.mock import patch
from wsgiref.simple_server import make_server

from cryptography.hazmat.primitives import serialization

from server.gateway import Gateway
from server.google_sandbox_login import AUTHORIZE, EDGE
from server.google_sandbox_relay import IdentityEdge, PUBLIC_HOST, protect_private
from server.live_oidc_flow import COOKIE
from server.live_oidc_http import START, RETURN, STATUS, SESSION
import test_audit_tls
import test_remote_client

GRANT='r'*43


class GoogleRelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_remote_client.RemoteTests.setUpClass()

    def setUp(self):
        self.calls=[]
        self.allow_redirect=True
        def private(env,start):
            path=env['PATH_INFO']
            self.calls.append((path,env.get('QUERY_STRING'),env.get('HTTP_COOKIE')))
            if path==START:
                location=AUTHORIZE+'?state=fake' if self.allow_redirect else 'https://foreign.test/?fake'
                return Gateway.reply(start,303,extra=(('Location',location),
                     ('Set-Cookie',f'{COOKIE}={"x"*43}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=300')))
            if path==RETURN:
                return Gateway.reply(start,303,extra=(('Location',STATUS),
                     ('Set-Cookie',f'{COOKIE}=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0'),
                     ('Set-Cookie',f'{SESSION}={"y"*43}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600')))
            return Gateway.reply(start,200)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        owner=test_remote_client.RemoteTests
        cert,key=root/'cert.pem',root/'key.pem'
        cert.write_bytes(owner.cert.public_bytes(serialization.Encoding.PEM))
        key.write_bytes(owner.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()))
        key.chmod(0o600)
        self.http=make_server('127.0.0.1',0,protect_private(private,GRANT),
                              handler_class=test_audit_tls.QuietTLSHandler)
        self.addCleanup(self.http.server_close)
        cfg=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        cfg.load_cert_chain(cert,key)
        self.http.socket=cfg.wrap_socket(self.http.socket,server_side=True)
        self.edge=IdentityEdge(grant=GRANT,certificate=cert.read_text())
        thread=threading.Thread(target=self.http.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(thread.join,3)
        self.addCleanup(self.http.shutdown)
        self.socket_patch=patch.object(self.edge,'_socket',lambda:http.client.HTTPSConnection(
            '127.0.0.1',self.http.server_port,context=self.edge.ctx,timeout=3))
        self.socket_patch.start()
        self.addCleanup(self.socket_patch.stop)

    def request(self,path,**extra):
        result=[]
        self.edge({'wsgi.url_scheme':'https','HTTP_HOST':PUBLIC_HOST,
                   'REQUEST_METHOD':'GET','PATH_INFO':path,**extra},
                   lambda status,headers:result.append((int(status[:3]),headers)))
        return result[0]

    def test_private_tls_fixed_paths_and_duplicate_cookie_relay(self):
        status,headers=self.request(START)
        self.assertEqual(status,303)
        self.assertEqual(dict(headers)['Location'],AUTHORIZE+'?state=fake')
        status,headers=self.request(RETURN,QUERY_STRING='state=fake&code=fixture',
                                    HTTP_COOKIE=COOKIE+'='+'x'*43)
        self.assertEqual(status,303)
        self.assertEqual(len([v for k,v in headers if k=='Set-Cookie']),2)
        self.assertEqual(self.calls[-1],(RETURN,'state=fake&code=fixture',COOKIE+'='+'x'*43))

    def test_payment_paths_and_caller_grants_never_reach_private(self):
        for p in ('/v1/checkout','/v1/live/license','/v1/stripe/sandbox/checkout-handoff'):
            self.assertEqual(self.request(p)[0],404)
        self.assertEqual(self.request(START,HTTP_X_AEVRIX_LOGIN_RELAY=GRANT)[0],400)
        self.assertEqual(self.request(START,HTTP_HOST='invalid.test')[0],400)
        self.assertEqual(self.calls,[])

    def test_wrong_grant_and_unexpected_redirect_fail_closed(self):
        self.edge.grant='q'*43
        self.assertEqual(self.request(START)[0],403)
        self.assertEqual(self.calls,[])
        self.edge.grant=GRANT
        self.allow_redirect=False
        self.assertEqual(self.request(START)[0],503)
