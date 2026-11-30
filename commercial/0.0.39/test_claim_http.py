import io
import json
import secrets
import unittest
from unittest.mock import patch

from server.audit import AuditError
from server.claim_http import ClaimEndpoint
from server.stripe_lookup import Unavailable
import test_delivery


class ClaimHTTPTests(unittest.TestCase):
    def setUp(self):
        self.d = test_delivery.DeliveryTests()
        self.d.setUp()
        self.addCleanup(self.d.doCleanups)
        self.f = self.d.f
        self.tick = 100
        self.app = self.make_app()

    def make_app(self, **kwargs):
        return ClaimEndpoint(self.d.claims, self.f.inbox, self.f.store, self.f.get,
                             'price_Replay', 'prod_Replay', 'example.test',
                             clock=lambda: self.tick, **kwargs)

    def send(self, **changes):
        env = {'wsgi.url_scheme':'https', 'HTTP_HOST':'example.test', 'PATH_INFO':'/v1/claim',
               'REQUEST_METHOD':'POST', 'CONTENT_LENGTH':'0', 'wsgi.input':io.BytesIO(),
               'HTTP_AUTHORIZATION':'Bearer '+self.d.cap}
        env.update(changes)
        seen = []
        body = b''.join(self.app(env, lambda s,h: seen.append((s, dict(h)))))
        self.assertEqual(len(seen), 1)
        status, headers = seen[0]
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(headers['Referrer-Policy'], 'no-referrer')
        self.assertEqual(headers['Content-Length'], str(len(body)))
        self.assertNotIn('Set-Cookie', headers)
        code = int(status.split()[0])
        if code != 200:
            self.assertEqual(body, b'')
        return code, body

    def test_paid_claim_and_retry_same_token(self):
        self.f.queue()
        code, body = self.send()
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body), {'invitation':self.f.token})
        before = self.f.rows()
        self.app = self.make_app()
        self.assertEqual(self.send(), (200, body))
        self.assertEqual(self.f.rows(), before)
        self.assertEqual(self.f.store.audit_checkpoint()[0], 1)
        self.assertEqual(len(self.f.calls), 14)

    def test_no_receipt_or_unpaid_denied(self):
        self.assertEqual(self.send(), (403,b''))
        self.assertEqual(self.f.calls, [])
        self.f.queue()
        self.f.data['session']['payment_status']='unpaid'
        self.assertEqual(self.send(), (403,b''))
        self.assertEqual(self.f.rows(), [])

    def test_wrong_and_missing_capability_no_reads(self):
        self.f.queue()
        for auth in ('', 'Bearer '+self.d.cap.split('.')[0]+'.'+secrets.token_urlsafe(32),
                     'Bearer '+self.d.cap+', Bearer '+self.d.cap):
            self.assertEqual(self.send(HTTP_AUTHORIZATION=auth), (403,b''))
        self.assertEqual(self.f.calls, [])

    def test_route_method_host_and_scheme(self):
        for changes, status in [({'PATH_INFO':'/v1/license'},404), ({'REQUEST_METHOD':'GET'},405),
                ({'HTTP_HOST':'other.test'},400), ({'wsgi.url_scheme':'http','HTTP_X_FORWARDED_PROTO':'https'},400)]:
            self.assertEqual(self.send(**changes)[0],status)
        self.assertEqual(self.f.calls, [])

    def test_no_query_browser_state_or_body(self):
        for key in ('SCRIPT_NAME','QUERY_STRING','HTTP_TRANSFER_ENCODING','HTTP_CONTENT_LENGTH',
                    'HTTP_CONTENT_ENCODING','HTTP_ORIGIN','HTTP_COOKIE','HTTP_RANGE','HTTP_X_AEVRIX_LICENSE'):
            with self.subTest(key=key): self.assertEqual(self.send(**{key:'x'})[0],400)
        for length in ('1','00','-1','1,2'):
            self.assertEqual(self.send(CONTENT_LENGTH=length)[0],400)
        self.assertEqual(self.f.calls, [])

    def test_expiry_refund_and_revocation(self):
        self.f.queue(); self.assertEqual(self.send()[0],200)
        self.f.data['charge']['amount_refunded']=100
        self.assertEqual(self.send()[0],403)
        self.f.data['charge']['amount_refunded']=0
        self.f.store.revoke('sub_Replay')
        self.assertEqual(self.send()[0],403)
        self.f.now += 300
        before = len(self.f.calls)
        self.assertEqual(self.send()[0],403)
        self.assertEqual(len(self.f.calls),before)

    def test_retry_after_backend_and_audit_failure(self):
        self.f.queue()
        with patch.object(self.app,'get',side_effect=Unavailable('secret fixture')):
            self.assertEqual(self.send(),(503,b''))
        with patch.object(self.f.audit,'append',side_effect=AuditError('secret fixture')):
            self.assertEqual(self.send(),(503,b''))
        self.assertEqual(self.f.rows(),[])
        self.assertEqual(self.send()[0],200)

    def test_global_limit_counts_invalid_and_resets(self):
        self.app = self.make_app(limit=2,window=60)
        for _ in range(2): self.assertEqual(self.send(HTTP_AUTHORIZATION='')[0],403)
        self.assertEqual(self.send()[0],429)
        self.assertEqual(self.f.calls,[])
        self.tick += 60
        self.f.queue()
        self.assertEqual(self.send()[0],200)

    def test_slots_refuse_and_recover(self):
        self.app = self.make_app(workers=1)
        self.app.slots.acquire()
        try: self.assertEqual(self.send()[0],503)
        finally: self.app.slots.release()
        self.f.queue(); self.assertEqual(self.send()[0],200)

    def test_constructor(self):
        for kwargs in ({'workers':0},{'limit':61},{'window':0}):
            with self.assertRaises(ValueError): self.make_app(**kwargs)

    def test_actual_loopback_tls(self):
        import datetime
        import http.client
        import ipaddress
        import ssl
        import threading
        from wsgiref.simple_server import make_server, WSGIRequestHandler
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.x509.oid import NameOID

        class TLSHandler(WSGIRequestHandler):
            def get_environ(self):
                env = super().get_environ(); env['HTTPS']='on'; return env
            def log_message(self,*args): pass

        key=ec.generate_private_key(ec.SECP256R1())
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'127.0.0.1')])
        now=datetime.datetime.now(datetime.timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
              .not_valid_after(now+datetime.timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([
                  x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False).sign(key,hashes.SHA256()))
        ca,private=self.f.root/'ca.pem',self.f.root/'tls.key'
        ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption())); private.chmod(0o600)
        self.f.queue()
        with make_server('127.0.0.1',0,self.app,handler_class=TLSHandler) as server:
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.minimum_version=ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(ca,private)
            original=server.get_request
            def accept():
                sock,addr=original(); sock.settimeout(3)
                try: return context.wrap_socket(sock,server_side=True),addr
                except BaseException: sock.close(); raise
            server.get_request=accept
            self.app.host=f'127.0.0.1:{server.server_port}'
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            try:
                trust=ssl.create_default_context(cafile=str(ca))
                for cap,status in ((self.d.cap,200),(self.d.cap,200),('bad',403)):
                    conn=http.client.HTTPSConnection('127.0.0.1',server.server_port,timeout=3,context=trust)
                    try:
                        conn.request('POST','/v1/claim',b'',{'Authorization':'Bearer '+cap})
                        response=conn.getresponse(); self.assertEqual(response.status,status)
                        body=response.read()
                        self.assertEqual(body,b'' if status==403 else json.dumps({'invitation':self.f.token},separators=(',',':')).encode())
                    finally: conn.close()
                self.assertEqual(self.f.store.audit_checkpoint()[0],1)
            finally: server.shutdown(); thread.join(3)
            self.assertFalse(thread.is_alive())
