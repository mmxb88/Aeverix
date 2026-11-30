from contextlib import closing
import http.client
import json
import secrets
import ssl
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
import urllib.request
from wsgiref.simple_server import make_server

from cryptography.hazmat.primitives import serialization
from server.beta import Denied
from server.invitations import digest
from server.sandbox_acceptance import PilotAcceptance
from server.sandbox_receipt_handoff import PrivateReceiptPush, relay_files
import test_audit_tls
import test_remote_client
import test_sandbox_acceptance
from test_sandbox_pilot import put
from test_webhooks import SECRET,event,signed


class SandboxRelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_remote_client.RemoteTests.setUpClass()

    def setUp(self):
        self.pass_through=urllib.request.build_opener
        fixture=test_sandbox_acceptance.OperatorAcceptanceTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.checkout()
        self.root=fixture.f.root
        self.now=int(time.time())
        self.clock=self.now
        self.pilot=PilotAcceptance(fixture.config,fixture.key,clock=lambda:self.clock)
        self.token=secrets.token_urlsafe(32)
        self.permit=put(self.root,'permit.json',json.dumps(dict(session='cs_test_Replay',
                        token_sha256=digest(self.token),created=self.now-1,expires=self.now+10)).encode())
        self.body=self.root/'raw'
        self.signature=self.root/'sig'
        self.record()
        cert=test_remote_client.RemoteTests.cert
        key=test_remote_client.RemoteTests.key
        self.ca=put(self.root,'ca.pem',cert.public_bytes(serialization.Encoding.PEM))
        server_key=put(self.root,'tls.pem',key.private_bytes(serialization.Encoding.PEM,
                       serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        self.http=make_server('127.0.0.1',0,lambda e,s:[],handler_class=test_audit_tls.QuietTLSHandler)
        self.addCleanup(self.http.server_close)
        self.origin=f'https://127.0.0.1:{self.http.server_port}'
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version=ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(self.ca,server_key)
        self.http.socket=context.wrap_socket(self.http.socket,server_side=True)
        self.http.set_app(PrivateReceiptPush(self.pilot,external_origin=self.origin,
                          permit_path=self.permit,webhook_secret=SECRET,allow=True))
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.thread.join,3)
        self.addCleanup(self.http.shutdown)

    def record(self, payload=None):
        value=event('evt_scoped','cs_test_Replay') if payload is None else payload
        body=json.dumps(value,indent=2).encode()+b'\n'
        raw,sig=signed(body,self.now)
        put(self.root,'raw',raw)
        put(self.root,'sig',sig.encode())

    def push(self, token=None, allow=True, receiver_origin=None):
        with patch('urllib.request.build_opener',new=self.pass_through):
            return relay_files(receiver_origin=receiver_origin or self.origin,cafile=self.ca,
                          body_path=self.body,signature_path=self.signature,
                          credential=token or self.token,allow=allow)

    def rows(self):
        with closing(self.pilot.inbox._connect()) as db:
            return db.execute('SELECT * FROM receipts').fetchall()

    def deny(self, code, func):
        with self.assertRaises(HTTPError) as response:
            func()
        self.assertEqual(response.exception.code,code)
        self.assertEqual(response.exception.read(),b'')
        response.exception.close()

    def test_tls_raw_bytes_and_minimal_durable_ack_dedup(self):
        # A semantically identical but differently encoded event must not pass HMAC.
        body=self.body.read_bytes()
        put(self.root,'raw',json.dumps(json.loads(body),separators=(',',':')).encode())
        self.deny(403,self.push)
        self.assertEqual(self.rows(),[])
        put(self.root,'raw',body)
        self.push(); self.push()
        self.assertEqual(len(self.rows()),1)
        self.assertEqual(self.rows()[0][:3],('evt_scoped','checkout.session.completed','cs_test_Replay'))
        stored=self.pilot.inbox.path.read_bytes()
        self.assertNotIn(body,stored)
        self.assertNotIn(self.token.encode(),stored)
        self.assertNotIn(self.signature.read_bytes(),stored)

    def test_expiry_invalid_auth_and_modes_and_no_provider_output(self):
        conn=http.client.HTTPSConnection('127.0.0.1',self.http.server_port,
                               context=ssl.create_default_context(cafile=self.ca),timeout=3)
        try:
            conn.request('GET','/v1/private/sandbox-receipt',
                         headers={'Authorization':'Bearer '+self.token})
            resp=conn.getresponse()
            self.assertEqual((resp.status,resp.read()),(405,b''))
        finally:
            conn.close()
        self.deny(401,lambda:self.push(secrets.token_urlsafe(32)))
        self.record(event('evt_other','cs_test_Other'))
        self.deny(403,self.push)
        self.record(dict(event('evt_live','cs_test_Replay'),livemode=True))
        self.deny(403,self.push)
        self.record()
        with self.assertRaises(URLError):
            self.push(receiver_origin=self.origin.replace('127.0.0.1','localhost'))
        self.clock += 11
        self.deny(401,self.push)
        self.assertEqual(self.rows(),[])
        with self.assertRaises(Denied): self.push(allow=False)

    def test_storage_failure_no_204_then_real_commit(self):
        with patch.object(self.pilot.inbox,'receive',side_effect=OSError('synthetic fail before commit')):
            self.deny(503,self.push)
        self.assertEqual(self.rows(),[])
        self.push()
        self.assertEqual(len(self.rows()),1)
