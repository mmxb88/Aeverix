import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from server.beta import Beta, Evidence
from server.invitations import Invitations
from server.gateway import Gateway, Budget
from license_guard import verify

class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store=Invitations.create(Path(self.tmp.name)/'db')
        self.token=self.store.issue('cus_test','sub_test',300)
        self.now=int(time.time());self.refunded=False;self.calls=0
        self.archive=Path(__file__).with_name('professional-original.zip').read_bytes()
        def lookup(c,s):
            self.calls+=1
            return Evidence(c,s,'in_test','price_test',False,True,True,True,self.refunded,False,self.now-60,self.now+3600,int(time.time()))
        self.beta=Beta(Ed25519PrivateKey.generate(),'price_test',[],lookup,self.archive,hashlib.sha256(self.archive).hexdigest(),registry=self.store)
        self.app=Gateway(self.beta,'https://sandbox.example.invalid')

    def request(self,path='/v1/license',method='POST',token=None,app=None,**kw):
        env={};setup_testing_defaults(env)
        env.update({'wsgi.url_scheme':'https','HTTP_HOST':'sandbox.example.invalid','PATH_INFO':path,'REQUEST_METHOD':method,'QUERY_STRING':'','CONTENT_LENGTH':'0','HTTP_AUTHORIZATION':'Bearer '+(self.token if token is None else token),'wsgi.input':io.BytesIO()});env.update(kw)
        result=[]
        def start(status,headers,exc_info=None):result.extend([int(status.split()[0]),dict(headers)])
        it=(app or self.app)(env,start) if env['CONTENT_LENGTH']=='0,0' else validator(app or self.app)(env,start)
        try: body=b''.join(it)
        finally:
            if hasattr(it,'close'): it.close()
        return (*result,body)

    def test_license_download(self):
        s,h,b=self.request();self.assertEqual(s,200);self.assertEqual(h['Cache-Control'],'no-store');self.assertEqual(int(h['Content-Length']),len(b))
        lic=json.loads(b)['license'];verify(lic,self.beta.trust('cus_test','sub_test'))
        s,h,b=self.request('/v1/download','GET',HTTP_X_AEVRIX_LICENSE=lic)
        self.assertEqual((s,b,h['X-Archive-SHA256']),(200,self.archive,self.beta.digest))
        self.assertEqual(self.calls,2)

    def test_origin_and_scheme(self):
        for kw in [{'HTTP_HOST':'other.invalid'},{'HTTP_HOST':'sandbox.example.invalid,other.invalid'},{'wsgi.url_scheme':'http','HTTP_X_FORWARDED_PROTO':'https'},{'HTTP_HOST':'other.invalid','HTTP_X_FORWARDED_HOST':'sandbox.example.invalid'}]:
            with self.subTest(kw=kw):self.assertEqual(self.request(**kw)[0],400)
        self.assertEqual(self.calls,0)

    def test_routes_and_framing(self):
        for kw in [{'QUERY_STRING':'x=1'},{'HTTP_ORIGIN':''},{'CONTENT_LENGTH':'1'},{'HTTP_TRANSFER_ENCODING':'chunked'},{'HTTP_RANGE':'bytes=0-1'},{'SCRIPT_NAME':'/prefix'},{'CONTENT_LENGTH':'0,0'}]:
            with self.subTest(kw=kw):self.assertEqual(self.request(**kw)[0],400)
        self.assertEqual(self.request('/missing')[0],404)
        self.assertEqual(self.request(method='GET')[0],405)
        self.assertEqual(self.request('/healthz','GET')[0],200)
        self.assertEqual(self.calls,0)

    def test_bearer_and_license(self):
        self.assertEqual(self.request(token='bad')[0],401)
        self.assertEqual(self.request(token='A'*43)[0],401)
        self.assertEqual(self.request('/v1/download','GET')[0],401)
        self.assertEqual(self.request('/v1/download','GET',HTTP_X_AEVRIX_LICENSE='a.b')[0],403)
        self.assertEqual(self.calls,0)

    def test_refund_revocation_and_restart(self):
        lic=json.loads(self.request()[2])['license'];self.refunded=True
        self.assertEqual(self.request('/v1/download','GET',HTTP_X_AEVRIX_LICENSE=lic)[0],403)
        self.refunded=False;self.store.revoke('sub_test');self.beta.registry=Invitations(self.store.path)
        self.assertEqual(self.request()[0],401)
        self.assertEqual(self.request('/v1/download','GET',HTTP_X_AEVRIX_LICENSE=lic)[0],401)

    def test_revoked_during_lookup(self):
        orig=self.beta.lookup
        def lookup(c,s):
            result=orig(c,s);self.store.revoke(s);return result
        self.beta.lookup=lookup
        self.assertEqual(self.request()[0],403)

    def test_rate_windows(self):
        clock=[100.0];budget=Budget(total=4,identity=2,window=10,clock=lambda:clock[0]);app=Gateway(self.beta,'https://sandbox.example.invalid',budget=budget)
        self.assertEqual([self.request(app=app)[0] for _ in range(3)],[200,200,429])
        self.assertEqual(self.request(app=app,token='bad')[0],401)
        s,h,_=self.request(app=app);self.assertEqual((s,h['Retry-After']),(429,'10'))
        clock[0]+=10;self.assertEqual(self.request(app=app)[0],200)
        self.assertEqual(self.calls,3)

    def test_concurrent_rate_atomic(self):
        b=Budget(total=8,identity=3)
        with ThreadPoolExecutor(max_workers=16) as pool:
            self.assertEqual(sum(pool.map(lambda _:b.admit(),range(64))),8)
            self.assertEqual(sum(pool.map(lambda _:b.admit('sub_test'),range(64))),3)

    def test_worker_ceiling_and_release(self):
        enter=threading.Event();release=threading.Event();orig=self.beta.lookup
        def lookup(c,s):
            enter.set();release.wait(3);return orig(c,s)
        self.beta.lookup=lookup;app=Gateway(self.beta,'https://sandbox.example.invalid',workers=1)
        with ThreadPoolExecutor(max_workers=2) as pool:
            f=pool.submit(self.request,app=app)
            try:
                self.assertTrue(enter.wait(2));self.assertEqual(self.request(app=app)[0],503)
            finally:release.set()
            self.assertEqual(f.result()[0],200)
        self.assertEqual(self.request(app=app)[0],200)

    def test_backend_failure_is_generic(self):
        def fail(*args):raise RuntimeError('SECRET INTERNAL DETAIL')
        self.beta.lookup=fail
        s,h,b=self.request();self.assertEqual((s,b),(503,b''));self.assertNotIn('SECRET',str(h))

    def test_real_tls_wsgi_client(self):
        import ssl
        from wsgiref.simple_server import WSGIRequestHandler, make_server
        from cryptography.hazmat.primitives import serialization
        from remote_client import Client
        import test_remote_client
        test_remote_client.RemoteTests.setUpClass()
        root=Path(self.tmp.name);ca=root/'ca.pem';key=root/'key.pem'
        ca.write_bytes(test_remote_client.RemoteTests.cert.public_bytes(serialization.Encoding.PEM))
        key.write_bytes(test_remote_client.RemoteTests.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        key.chmod(0o600);ca.chmod(0o600)
        class Handler(WSGIRequestHandler):
            def get_environ(self):
                env=super().get_environ()
                if isinstance(self.connection,ssl.SSLSocket):env['HTTPS']='on'
                return env
            def log_message(self,*args): pass
        with make_server('127.0.0.1',0,lambda e,s:[],handler_class=Handler) as http:
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_2;context.load_cert_chain(ca,key)
            original=http.get_request
            def accept():
                sock,addr=original();sock.settimeout(3)
                try:return context.wrap_socket(sock,server_side=True),addr
                except BaseException:sock.close();raise
            http.get_request=accept
            origin=f'https://127.0.0.1:{http.server_port}';http.set_app(Gateway(self.beta,origin))
            cfg=root/'connection.json';cfg.write_text(json.dumps({'origin':origin,'trust':self.beta.trust('cus_test','sub_test')}));cfg.chmod(0o600)
            client=Client(cfg,cafile=ca);lic=root/'license.txt';out=root/'download.zip'
            t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
            try:
                client.activate(self.token,lic);client.download(self.token,lic,out);self.assertEqual(out.read_bytes(),self.archive)
                self.refunded=True
                with self.assertRaises(OSError):client.download(self.token,lic,out)
                self.assertEqual(out.read_bytes(),self.archive)
            finally:http.shutdown();t.join(3)

    def test_configuration(self):
        for v in [0,5,True]:
            with self.assertRaises(ValueError):Gateway(self.beta,'https://sandbox.example.invalid',workers=v)
        with self.assertRaises(ValueError):Gateway(self.beta,'http://example.invalid')
        self.beta.registry=None
        with self.assertRaises(ValueError):Gateway(self.beta,'https://sandbox.example.invalid')

if __name__=='__main__':unittest.main()
