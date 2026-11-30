import hashlib
import http.client
import json
import multiprocessing
from pathlib import Path
import secrets
import ssl
import tempfile
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from wsgiref.simple_server import make_server

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from remote_client import Client
from server.beta import Beta
from server.checkout_binding import AuthenticatedBuyer
from server.gateway import Gateway
from server.invitations import Invitations, digest
from server.run import ARCHIVE_SHA256
from server.sandbox_binding import SandboxBinding
from server.sandbox_pilot import ApprovedPilotBuyer, assemble_pilot
from server.stripe_checkout import StripeSandboxCheckout
from server.stripe_lookup import StripeLookup
from server.webhooks import Inbox
import test_audit_tls
import test_fulfillment
import test_remote_client
import test_sandbox_binding
from test_webhooks import SECRET, event, signed

SOURCE=Path(__file__).resolve().parent
BUYER=AuthenticatedBuyer('a'*64,'cus_Replay')


def put(root,name,data):
    p=root/name
    p.write_bytes(data)
    p.chmod(0o600)
    return p


def sandbox_worker(send, stop, root, f, adapter_fixture, checkpoint, signer):
    f.store=Invitations(f.store.path,audit=f.audit,checkpoint=checkpoint)
    f.inbox=Inbox(f.inbox.path)
    archive=(SOURCE/'professional-original.zip').read_bytes()
    price,product='price_Replay','prod_Replay'
    with make_server('127.0.0.1',0,lambda e,s:[],handler_class=test_audit_tls.QuietTLSHandler) as http:
        origin=f'https://127.0.0.1:{http.server_port}'
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(root/'ca.pem',root/'tls.pem')
        http.socket=context.wrap_socket(http.socket,server_side=True)
        lookup=StripeLookup(f.get,price,product)
        beta=Beta(Ed25519PrivateKey.from_private_bytes(signer),price,[],lookup,archive,
                  ARCHIVE_SHA256,registry=f.store)
        gate=Gateway(beta,origin)
        with patch('server.stripe_checkout.urllib.request.build_opener') as npm:
            npm.return_value.open.side_effect=adapter_fixture.response
            adapter=StripeSandboxCheckout(key='rk_test_fixture',return_origin=origin,price=price,product=product)
            http.set_app(assemble_pilot(gate,external_origin=origin,inbox=f.inbox,
                         binding_path=root/'binding',adapter=adapter,webhook_secret=SECRET,buyer_path=root/'buyer.json'))
            http.timeout=0.1
            send.send((http.server_port,beta.trust('cus_Replay','sub_Replay')))
            send.close()
            while not stop.is_set():
                http.handle_request()


class SandboxPilotTests(unittest.TestCase):
    def test_private_credential_config_does_not_store_or_return_bearer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            token=secrets.token_urlsafe(32)
            p=put(root,'buyer.json',json.dumps(dict(principal=BUYER.principal,customer=BUYER.customer,
                                               credential_sha256=digest(token))).encode())
            verifier=ApprovedPilotBuyer(p)
            self.assertNotIn(token,p.read_text())
            self.assertEqual(verifier(token),BUYER)
            self.assertIsNone(verifier(secrets.token_urlsafe(32)))
            p.chmod(0o644)
            with self.assertRaises(ValueError): ApprovedPilotBuyer(p)

    def test_two_real_tls_processes_signed_receipt_bound_invite_license_archive_revoke(self):
        fixture=test_fulfillment.FulfillmentTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        root=fixture.root
        token=secrets.token_urlsafe(32)
        put(root,'buyer.json',json.dumps(dict(principal=BUYER.principal,customer=BUYER.customer,
                                            credential_sha256=digest(token))).encode())
        signer=Ed25519PrivateKey.generate().private_bytes_raw()
        test_remote_client.RemoteTests.setUpClass()
        cert=test_remote_client.RemoteTests.cert
        key=test_remote_client.RemoteTests.key
        ca=put(root,'ca.pem',cert.public_bytes(serialization.Encoding.PEM))
        put(root,'tls.pem',key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                            serialization.NoEncryption()))
        binding=SandboxBinding.create(root/'binding',authenticate=lambda:BUYER,price='price_Replay',
                                      product='prod_Replay')
        mock=test_sandbox_binding.SandboxBindingTests()
        mock.f,mock.calls,mock.intent=fixture,[],{}
        with patch('server.stripe_checkout.urllib.request.build_opener') as opener:
            opener.return_value.open.side_effect=mock.response
            adapter=StripeSandboxCheckout(key='rk_test_fixture',price='price_Replay',product='prod_Replay',
                                           return_origin='https://sandbox.example.invalid',allow_create=True)
            self.assertEqual(binding.start(adapter.create),'cs_test_Replay')
        self.assertEqual([verb for verb,_ in mock.calls],['POST'])
        ctx=multiprocessing.get_context('fork')

        def start_worker(cp):
            read,write=ctx.Pipe(duplex=False)
            stop=ctx.Event()
            proc=ctx.Process(target=sandbox_worker,args=(write,stop,root,fixture,mock,cp,signer))
            proc.start()
            write.close()
            def finish():
                stop.set()
                proc.join(4)
                if proc.is_alive():
                    proc.terminate()
                    proc.join(4)
                self.assertEqual(proc.exitcode,0)
            self.addCleanup(finish)
            self.assertTrue(read.poll(5))
            port,trust=read.recv()
            read.close()
            config=put(root,'client-'+str(port)+'.json',
                       json.dumps(dict(origin=f'https://127.0.0.1:{port}',trust=trust)).encode())
            return proc,stop,port,Client(config,cafile=ca)

        ssl_client=ssl.create_default_context(cafile=ca)
        def call(port,path,*,credential=None,body=None,more=None):
            headers=dict(more or {})
            if credential:
                headers['Authorization']='Bearer '+credential
            conn=http.client.HTTPSConnection('127.0.0.1',port,context=ssl_client,timeout=5)
            try:
                conn.request('POST',path,body=body,headers=headers)
                resp=conn.getresponse()
                return resp.status,resp.read()
            finally:
                conn.close()

        p1,e1,first_port,c1=start_worker(fixture.store.audit_checkpoint())
        self.assertEqual(call(first_port,'/v1/sandbox/claim'),(401,b''))
        self.assertEqual(call(first_port,'/v1/claim',credential=token),(404,b''))
        self.assertEqual(call(first_port,'/v1/sandbox/claim?session=browser',credential=token),(400,b''))
        self.assertEqual(call(first_port,'/v1/sandbox/claim',credential=token),(403,b''))
        t=int(time.time())
        raw,sig=signed(event('evt_pilot','cs_test_Replay'),t)
        for _ in range(2):
            self.assertEqual(call(first_port,'/v1/stripe/webhook',body=raw,
                                  more={'Content-Type':'application/json','Stripe-Signature':sig}),(204,b''))
        code,body=call(first_port,'/v1/sandbox/claim',credential=token)
        self.assertEqual(code,200)
        invite=json.loads(body)['invitation']
        lic,out=root/'professional.lic',root/'protected.zip'
        c1.activate(invite,lic); c1.download(invite,lic,out)
        self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(),ARCHIVE_SHA256)
        e1.set(); p1.join(5)
        self.assertEqual(p1.exitcode,0)
        cp=fixture.store.audit_checkpoint()
        self.assertEqual(cp[0],3)
        p2,e2,second_port,c2=start_worker(cp)
        self.assertNotEqual(p1.pid,p2.pid)
        self.assertEqual(call(second_port,'/v1/sandbox/claim',credential=token),(200,body))
        self.assertEqual(fixture.store.audit_checkpoint(),cp)
        c2.download(invite,lic,out)
        self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(),ARCHIVE_SHA256)
        fixture.now=int(time.time())
        self.assertTrue(fixture.store.revoke('sub_Replay'))
        self.assertEqual(call(second_port,'/v1/sandbox/claim',credential=token),(403,b''))
        with self.assertRaises(HTTPError) as denied:
            c2.download(invite,lic,out)
        self.assertEqual(denied.exception.code,401)
        denied.exception.close()
        self.assertEqual(hashlib.sha256(out.read_bytes()).hexdigest(),ARCHIVE_SHA256)
