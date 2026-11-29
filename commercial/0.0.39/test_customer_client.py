import datetime
import http.client
import ipaddress
import io
import json
import os
import ssl
import threading
import unittest
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError
from wsgiref.simple_server import make_server, WSGIRequestHandler

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from customer_client import retrieve, activate_saved, download_saved, main
from license_guard import LicenseError, verify
from remote_client import Client
from server.commercial_app import assemble
from test_webhooks import NOW, SECRET
import test_commercial_app


class Response(io.BytesIO):
    status = 200
    def __init__(self, body, url):
        super().__init__(body)
        self.url = url
        self.headers = Message()
        self.headers['Content-Type'] = 'application/json'
        self.headers['Content-Length'] = str(len(body))
        self.headers['Cache-Control'] = 'no-store'
    def geturl(self): return self.url


class CustomerTests(unittest.TestCase):
    def setUp(self):
        self.a = test_commercial_app.CommercialAppTests()
        self.a.setUp()
        self.addCleanup(self.a.doCleanups)
        self.f = self.a.f
        self.cap = self.a.d.cap
        root = self.f.root
        self.config, self.inv, self.license, self.archive = [root/n for n in ('client.json','invitation','license','download.zip')]
        self.write_config('https://example.test')
        self.client = Client(self.config)

    def write_config(self, origin):
        self.config.write_text(json.dumps({'origin':origin,'trust':self.a.beta.trust('cus_Replay','sub_Replay')}))
        self.config.chmod(0o600)

    def response(self, body=None):
        return Response(body if body is not None else json.dumps({'invitation':self.f.token}).encode(), self.client.origin+'/v1/claim')

    def test_retrieve_private_file_and_request(self):
        with patch.object(self.client.opener, 'open', return_value=self.response()) as opened:
            retrieve(self.client,self.cap,self.inv)
            req = opened.call_args.args[0]
            self.assertEqual(req.full_url,'https://example.test/v1/claim')
            self.assertEqual(req.get_method(),'POST')
            self.assertEqual(req.get_header('Authorization'),'Bearer '+self.cap)
            self.assertNotIn(self.cap,req.full_url)
        self.assertEqual(self.inv.read_text(),self.f.token+'\n')
        if os.name=='posix': self.assertEqual(self.inv.stat().st_mode & 0o777,0o600)

    def test_malformed_capability_no_network(self):
        with patch.object(self.client.opener,'open') as opened:
            for cap in ('', 'https://example.test/'+self.cap, '0'*64+'.'+'a'*43):
                with self.assertRaises(LicenseError): retrieve(self.client,cap,self.inv)
            opened.assert_not_called()
        self.assertFalse(self.inv.exists())

    def test_bad_response_preserves_file(self):
        self.inv.write_text('existing'); self.inv.chmod(0o600)
        responses=[self.response(b'{'),self.response(b'{"invitation":"bad"}'),self.response(b'{"invitation":"a","invitation":"b"}')]
        for key,value in [('Content-Length','1'),('Transfer-Encoding','chunked'),('Content-Encoding','gzip'),('Content-Type','text/html'),('Cache-Control','public')]:
            res=self.response(); del res.headers[key]; res.headers[key]=value; responses.append(res)
        res=self.response(); res.url='https://other.test/v1/claim'; responses.append(res)
        res=self.response(); res.status=302; responses.append(res)
        for res in responses:
            with patch.object(self.client.opener,'open',return_value=res):
                with self.assertRaises(ValueError): retrieve(self.client,self.cap,self.inv)
            self.assertEqual(self.inv.read_text(),'existing')

    def test_protected_inputs_and_aliases(self):
        self.inv.write_text(self.f.token+'\n'); self.inv.chmod(0o600)
        self.license.write_text('existing'); self.license.chmod(0o600)
        with patch.object(self.client.opener,'open') as opened:
            for path in (self.config,):
                with self.assertRaises(LicenseError): retrieve(self.client,self.cap,path)
            with self.assertRaises(LicenseError): activate_saved(self.client,self.inv,self.inv)
            with self.assertRaises(LicenseError): download_saved(self.client,self.inv,self.license,self.inv)
            opened.assert_not_called()
        self.assertEqual(self.inv.read_text(),self.f.token+'\n')

    def test_cli_requires_interactive_claim(self):
        with patch('customer_client.sys.stdin.isatty',return_value=False), patch('customer_client.getpass.getpass') as prompt:
            self.assertEqual(main(['--config',str(self.config),'--invitation-file',str(self.inv),'claim']),3)
            prompt.assert_not_called()
        self.assertFalse(self.inv.exists())

    def test_tls_customer_flow(self):
        class TLSHandler(WSGIRequestHandler):
            def get_environ(self):
                env=super().get_environ(); env['HTTPS']='on'; return env
            def log_message(self,*args): pass
        key=ec.generate_private_key(ec.SECP256R1())
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'127.0.0.1')])
        now=datetime.datetime.now(datetime.timezone.utc)
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=5))
              .not_valid_after(now+datetime.timedelta(hours=1)).add_extension(x509.SubjectAlternativeName([
                  x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False).sign(key,hashes.SHA256()))
        ca,private=self.f.root/'ca.pem',self.f.root/'tls.key'
        ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM)); ca.chmod(0o600)
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption())); private.chmod(0o600)
        with make_server('127.0.0.1',0,self.a.app,handler_class=TLSHandler) as server:
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.minimum_version=ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(ca,private)
            original=server.get_request
            def accept():
                sock,addr=original(); sock.settimeout(3)
                try: return context.wrap_socket(sock,server_side=True),addr
                except BaseException: sock.close(); raise
            server.get_request=accept
            self.a.gateway.host=f'127.0.0.1:{server.server_port}'
            server.set_app(assemble(self.a.gateway,self.f.inbox,self.a.d.claims,SECRET))
            self.write_config('https://'+self.a.gateway.host)
            client=Client(self.config,cafile=ca)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            try:
                with patch('time.time',return_value=NOW), patch('remote_client.ARCHIVE_SHA256',self.a.pin):
                    with self.assertRaises(HTTPError) as err: retrieve(client,self.cap,self.inv)
                    self.assertEqual(err.exception.code,403); err.exception.close()
                    raw,sig=self.f.receipt
                    conn=http.client.HTTPSConnection('127.0.0.1',server.server_port,timeout=3,context=ssl.create_default_context(cafile=str(ca)))
                    try:
                        conn.request('POST','/v1/stripe/webhook',raw,{'Content-Type':'application/json','Stripe-Signature':sig})
                        res=conn.getresponse(); self.assertEqual(res.status,204); self.assertEqual(res.read(),b'')
                    finally: conn.close()
                    retrieve(client,self.cap,self.inv)
                    retrieve(client,self.cap,self.inv)
                    activate_saved(client,self.inv,self.license)
                    verify(self.license.read_text().strip(),client.trust,NOW)
                    download_saved(client,self.inv,self.license,self.archive)
                    self.assertEqual(self.archive.read_bytes(),self.a.archive)
                    self.f.data['charge']['amount_refunded']=100
                    with self.assertRaises(HTTPError) as err: download_saved(client,self.inv,self.license,self.archive)
                    self.assertEqual(err.exception.code,403); err.exception.close()
                    self.assertEqual(self.archive.read_bytes(),self.a.archive)
                    self.f.store.revoke('sub_Replay')
                    with self.assertRaises(HTTPError) as err: activate_saved(client,self.inv,self.license)
                    self.assertEqual(err.exception.code,401); err.exception.close()
            finally: server.shutdown(); thread.join(3)
            self.assertFalse(thread.is_alive())
