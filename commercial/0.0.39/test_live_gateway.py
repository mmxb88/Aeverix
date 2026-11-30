import hashlib
import http.client
import json
from pathlib import Path
import ssl
import tempfile
import threading
import time
import unittest
from wsgiref.simple_server import make_server

from cryptography.hazmat.primitives import serialization
from server.checkout_binding import AuthenticatedBuyer, CheckoutBinding
from server.live_delivery import LiveDelivery
from server.live_gateway import LiveGateway
from server.live_handoff import CANDIDATE_SHA256
from server.live_license import LiveIssuer, verify_live
import test_audit_tls
import test_checkout_binding
import test_live_delivery
import test_remote_client


class LiveGatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_remote_client.RemoteTests.setUpClass()

    def setUp(self):
        self.payment = test_live_delivery.LiveDeliveryTests()
        self.payment.setUp()
        self.addCleanup(self.payment.doCleanups)
        self.checkout = test_checkout_binding.CheckoutBindingTests()
        self.checkout.setUp()
        self.addCleanup(self.checkout.doCleanups)
        self.checkout.binding.start(self.checkout.create)
        self.i = LiveIssuer(**self.payment.config)
        self.valid_subject = AuthenticatedBuyer('a'*64,'cus_A')
        self.subject = self.valid_subject
        self.auth = 'A'*43
        self.checkout_reads = []
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root=Path(temp.name)
        cert=test_remote_client.RemoteTests.cert
        key=test_remote_client.RemoteTests.key
        ca, private = root/'ca.pem', root/'server.pem'
        ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        ca.chmod(0o600); private.chmod(0o600)
        self.http=make_server('127.0.0.1',0,lambda e,s:[],handler_class=test_audit_tls.QuietTLSHandler)
        self.addCleanup(self.http.server_close)
        self.origin=f'https://127.0.0.1:{self.http.server_port}'
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(ca,private)
        self.http.socket=context.wrap_socket(self.http.socket,server_side=True)
        self.context=ssl.create_default_context(cafile=ca)
        self.http.set_app(self.app())
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join,3)
        self.addCleanup(self.http.shutdown)

    def app(self, source=None):
        def get(session):
            self.checkout_reads.append(session)
            return self.checkout.paid(session)
        return LiveGateway(external_origin=self.origin,source=source or Path(__file__).parent,
                           paths=(self.checkout.path,self.payment.path),issuer=self.i,
                           inbox=self.payment.inbox,validate_bearer=lambda t:self.subject if t==self.auth else None,
                           checkout_get=get,items_get=self.checkout.items)

    def request(self, method, path, *, auth=None, token=None, extra=None, body=None):
        headers=dict(extra or {})
        if auth is not False:
            headers['Authorization']='Bearer '+(auth or self.auth)
        if token is not None:
            headers['X-Aevrix-License']=token
        conn=http.client.HTTPSConnection('127.0.0.1',self.http.server_port,context=self.context,timeout=4)
        try:
            conn.request(method,path,body=body,headers=headers)
            response=conn.getresponse()
            return response.status,dict(response.getheaders()),response.read()
        finally:
            conn.close()

    def issue(self):
        status,h,body=self.request('POST','/v1/live/license')
        self.assertEqual(status,200)
        self.assertEqual(h['Cache-Control'],'no-store')
        self.assertEqual(int(h['Content-Length']),len(body))
        token=json.loads(body)['license']
        self.assertIs(verify_live(token,self.i.trust('cus_A','sub_A'))['live_mode'],True)
        return token

    def test_real_tls_retry_reopen_and_exact_pinned_download(self):
        token=self.issue()
        self.http.set_app(self.app()) # new gateway, per-request SQLite reopened
        self.assertEqual(self.issue(),token)
        status,h,archive=self.request('GET','/v1/live/download',token=token)
        self.assertEqual(status,200)
        self.assertEqual(h['Content-Type'],'application/zip')
        self.assertEqual(h['Cache-Control'],'no-store')
        self.assertEqual(hashlib.sha256(archive).hexdigest(),h['X-Archive-SHA256'])
        self.assertEqual(h['X-Archive-SHA256'],CANDIDATE_SHA256)
        self.assertEqual(self.payment.rows(),1)
        self.assertEqual(len(self.payment.calls),15)

    def test_route_auth_and_never_issue_on_download(self):
        status,h,body=self.request('GET','/v1/live/download',token='A.B')
        self.assertEqual((status,body),(403,b''))
        self.assertEqual(self.payment.rows(),0)
        self.assertEqual(self.payment.calls,[])
        before=len(self.checkout_reads)
        for method,path,kw,expected in (
            ('POST','/v1/live/license?bearer=notaccepted',{},400),
            ('POST','/v1/live/license',{'auth':False},401),
            ('POST','/v1/live/license',{'extra':{'Cookie':'notaccepted'}},400),
            ('POST','/v1/live/license',{'extra':{'Host':'unexpected.invalid'}},400),
            ('POST','/v1/live/license',{'body':b'x'},400),
            ('GET','/v1/live/license',{},405)):
            self.assertEqual(self.request(method,path,**kw)[0],expected)
        self.assertEqual(len(self.checkout_reads),before)
        self.assertEqual(self.payment.rows(),0)

    def test_refund_revocation_identity_and_mode_fail_closed(self):
        token=self.issue()
        charge=self.payment.fixture['/v1/charges/ch_A']
        charge['amount_refunded']=1
        self.assertEqual(self.request('GET','/v1/live/download',token=token)[0],403)
        charge['amount_refunded']=0
        self.checkout.extra['livemode']=False
        self.assertEqual(self.request('GET','/v1/live/download',token=token)[0],403)
        self.checkout.extra.clear()
        self.subject=AuthenticatedBuyer('b'*64,'cus_A')
        self.assertEqual(self.request('GET','/v1/live/download',token=token)[0],403)
        self.subject=self.valid_subject
        store=LiveDelivery(self.payment.path,issuer=self.i,authorize_buyer=lambda *a:'a'*64)
        store.revoke_subscription('sub_A')
        self.http.set_app(self.app()) # old credential remains, revocation survives reopening
        self.assertEqual(self.request('GET','/v1/live/download',token=token)[0],403)
        self.assertEqual(self.request('POST','/v1/live/license')[0],403)
        self.assertEqual(self.payment.rows(),1)

    def test_missing_paid_receipt_never_issues(self):
        from contextlib import closing
        import sqlite3
        with closing(sqlite3.connect(self.payment.inbox.path)) as db, db:
            db.execute('DELETE FROM receipts')
        self.assertEqual(self.request('POST','/v1/live/license')[0],403)
        self.assertEqual(self.payment.rows(),0)

    def test_bad_package_source_refuses_startup(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(OSError):
                self.app(Path(empty))
