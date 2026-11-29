import datetime
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, ed25519
from cryptography.x509.oid import NameOID
from remote_client import Client, origin
from server.beta import Beta, Evidence
from server.invitations import Invitations
from server.tls_local import make_tls_server


class RemoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'AEVRIX test only')])
        now=datetime.datetime.now(datetime.timezone.utc)
        cls.cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(cls.key.public_key())
                  .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(days=1))
                  .not_valid_after(now+datetime.timedelta(days=1)).add_extension(x509.BasicConstraints(ca=True,path_length=None),critical=True)
                  .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address('127.0.0.1'))]),critical=False)
                  .sign(cls.key,hashes.SHA256()))

    def write(self,name,body):
        path=self.root/name;path.write_bytes(body);path.chmod(0o600);return path

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.now=int(time.time());self.refunded=False
        self.store=Invitations.create(self.root/'db');self.token=self.store.issue('cus_test','sub_test',300)
        self.archive=Path(__file__).with_name('professional-original.zip').read_bytes()
        def lookup(c,s):
            return Evidence(c,s,'in_test','price_test',False,True,True,True,self.refunded,False,self.now-60,self.now+3600,int(time.time()))
        self.beta=Beta(ed25519.Ed25519PrivateKey.generate(),'price_test',[],lookup,self.archive,hashlib.sha256(self.archive).hexdigest(),registry=self.store)
        ca=self.write('ca.pem',self.cert.public_bytes(serialization.Encoding.PEM));self.ca=ca
        key=self.write('key.pem',self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        self.server=make_tls_server(self.beta,ca,key);self.addCleanup(self.server.server_close)
        self.origin=f'https://127.0.0.1:{self.server.server_port}'
        self.config=self.write('connection.json',json.dumps(dict(origin=self.origin,trust=self.beta.trust('cus_test','sub_test'))).encode())
        self.license=self.write('license.txt',b'previous');self.out=self.write('download.zip',b'previous')
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.addCleanup(self.thread.join,3);self.addCleanup(self.server.shutdown)
        self.client=Client(self.config,cafile=self.ca)

    def test_real_tls_activation_download_refund_and_revoke(self):
        self.client.activate(self.token,self.license);self.client.download(self.token,self.license,self.out)
        self.assertEqual(self.out.read_bytes(),self.archive)
        if os.name=='posix':self.assertEqual(self.license.stat().st_mode & 0o777,0o600)
        self.refunded=True
        with self.assertRaises(OSError):self.client.download(self.token,self.license,self.out)
        self.refunded=False;self.store.revoke('sub_test')
        with self.assertRaises(OSError):self.client.activate(self.token,self.license)
        self.assertEqual(self.out.read_bytes(),self.archive)

    def test_untrusted_certificate(self):
        with self.assertRaises(OSError):Client(self.config).activate(self.token,self.license)
        self.assertEqual(self.license.read_bytes(),b'previous')

    def test_hostname_mismatch(self):
        self.config.write_text(json.dumps(dict(origin=self.origin.replace('127.0.0.1','localhost'),trust=self.beta.trust('cus_test','sub_test'))))
        with self.assertRaises(OSError):Client(self.config,cafile=self.ca).activate(self.token,self.license)
        self.assertEqual(self.license.read_bytes(),b'previous')

    def test_origin_rejections(self):
        for v in ['http://example.com','https://user@example.com','https://example.com/','https://example.com?q=x','https://example.com#x','https://example.com:65536','https://a..b','https://-x.com','https://a.com\n','https://example.com:0']:
            with self.subTest(v=v),self.assertRaises(ValueError):origin(v)
        self.assertEqual(origin('https://example.com'),'https://example.com')

    def test_bad_invitation_and_input_overwrite(self):
        with self.assertRaises(ValueError):self.client.activate('bad',self.license)
        with self.assertRaises(ValueError):self.client.activate(self.token,self.config)
        with self.assertRaises(ValueError):self.client.activate(self.token,self.ca)
        self.client.activate(self.token,self.license)
        with self.assertRaises(ValueError):self.client.download(self.token,self.license,self.license)

    @unittest.skipUnless(os.name=='posix','POSIX permissions')
    def test_permissions_and_symlinks(self):
        self.config.chmod(0o644)
        with self.assertRaises(ValueError):Client(self.config,cafile=self.ca)
        self.config.chmod(0o600)
        self.out.unlink();self.out.symlink_to(self.config)
        with self.assertRaises(ValueError):self.client.activate(self.token,self.out)
        self.out.unlink();os.link(self.config,self.out)
        with self.assertRaises(ValueError):self.client.activate(self.token,self.out)

    def test_redirect_never_followed(self):
        calls=[];original=self.server.RequestHandlerClass
        class Redirect(original):
            def do_POST(self):
                calls.append(self.path);self.reply(307,extra=[('Location','/redirected')])
        self.server.RequestHandlerClass=Redirect
        with self.assertRaises(OSError):self.client.activate(self.token,self.license)
        self.assertEqual(calls,['/v1/license']);self.assertEqual(self.license.read_bytes(),b'previous')

    def test_archive_body_integrity(self):
        self.client.activate(self.token,self.license);original=self.server.RequestHandlerClass
        class Corrupt(original):
            def do_GET(self):self.reply(200,b'corrupted','application/zip',[('X-Archive-SHA256',self.server.digest)])
        self.server.digest=self.beta.digest;self.server.RequestHandlerClass=Corrupt
        with self.assertRaises(ValueError):self.client.download(self.token,self.license,self.out)
        self.assertEqual(self.out.read_bytes(),b'previous')

    def test_wrong_independent_signing_key(self):
        cfg=json.loads(self.config.read_text());cfg['trust']['public_key_hex']='00'*32
        self.config.write_text(json.dumps(cfg))
        with self.assertRaises(ValueError):Client(self.config,cafile=self.ca).activate(self.token,self.license)
        self.assertEqual(self.license.read_bytes(),b'previous')

    def test_invalid_license_before_download(self):
        calls=[];original=self.server.RequestHandlerClass
        class Observe(original):
            def do_GET(self):calls.append(self.path);super().do_GET()
        self.server.RequestHandlerClass=Observe
        with self.assertRaises(ValueError):self.client.download(self.token,self.license,self.out)
        self.assertEqual(calls,[]);self.assertEqual(self.out.read_bytes(),b'previous')

    def test_bad_framing_and_signature(self):
        original=self.server.RequestHandlerClass
        class Invalid(original):
            def do_POST(self):self.reply(200,b'{"license":"a.b"}','application/json')
        self.server.RequestHandlerClass=Invalid
        with self.assertRaises(ValueError):self.client.activate(self.token,self.license)
        self.assertEqual(self.license.read_bytes(),b'previous')
        class Duplicated(original):
            def do_POST(self):self.reply(200,b'{}','application/json',[('Content-Length','2')])
        self.server.RequestHandlerClass=Duplicated
        with self.assertRaises(ValueError):self.client.activate(self.token,self.license)
        self.assertEqual(self.license.read_bytes(),b'previous')

if __name__=='__main__':unittest.main()
