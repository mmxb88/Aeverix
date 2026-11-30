"""Synthetic material, real TLS hostname validation, no external services."""
from hashlib import sha256
import io
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
from unittest import TestCase
from unittest.mock import patch

from cryptography import x509

from server import live_webhook_relay as relay
from server.live_private_start import PrivateLiveListener
from server.live_relay_material import create, CERTIFICATE, PRIVATE_KEY, GRANT
from server.live_webhook_http import LiveWebhookEndpoint, PATH
import test_live_webhook_http as fixture
from test_live_webhooks import NOW, event, signed

HOST='commercial.example.invalid'


class RelayMaterialTests(TestCase):
    def setUp(self):
        root=TemporaryDirectory();self.addCleanup(root.cleanup)
        self.root=Path(root.name)

    def test_offline_generator_is_private_distinct_and_never_overwrites(self):
        dirs=[self.root/name for name in ('a','b')]
        metadata=[create(p) for p in dirs]
        self.assertNotEqual(metadata[0]['certificate_der_sha256'],metadata[1]['certificate_der_sha256'])
        self.assertNotEqual((dirs[0]/GRANT).read_bytes(),(dirs[1]/GRANT).read_bytes())
        for p,m in zip(dirs,metadata):
            self.assertEqual(p.stat().st_mode&0o777,0o700)
            self.assertTrue(all(f.stat().st_mode&0o777==0o600 for f in p.iterdir()))
            san=x509.load_pem_x509_certificate((p/CERTIFICATE).read_bytes()).extensions.get_extension_for_class(
                x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
            self.assertEqual(san,[relay.PRIVATE_HOST])
            self.assertEqual(sha256((p/CERTIFICATE).read_bytes()).hexdigest(),m['certificate_pem_sha256'])
        before={f.name:f.read_bytes() for f in dirs[0].iterdir()}
        with self.assertRaises(FileExistsError):create(dirs[0])
        self.assertEqual(before,{f.name:f.read_bytes() for f in dirs[0].iterdir()})
        alias=self.root/'alias';alias.symlink_to(dirs[0],target_is_directory=True)
        with self.assertRaises(ValueError):create(alias/'ignored')

    def test_cli_stdout_contains_only_public_certificate_metadata(self):
        p=self.root/'cli'
        result=subprocess.run([sys.executable,'-B','-m','server.live_relay_material',
                           '--new-private-directory',str(p)],check=True,capture_output=True)
        self.assertFalse(result.stderr)
        self.assertEqual(result.stdout,(p/'public-metadata.json').read_bytes())
        self.assertNotIn((p/GRANT).read_bytes(),result.stdout)
        self.assertNotIn(b'PRIVATE KEY',result.stdout)

    def test_dedicated_cert_and_grant_work_across_real_private_tls(self):
        p=self.root/'tls';meta=create(p)
        f=fixture.LiveWebhookHTTPTests();f.setUp();self.addCleanup(f.doCleanups)
        receiver=LiveWebhookEndpoint(f.inbox,HOST,clock=lambda:NOW)
        grant=(p/GRANT).read_text()
        server=PrivateLiveListener(('127.0.0.1',0),receiver=receiver,grant=grant,
                         tls_identity=(p/CERTIFICATE,p/PRIVATE_KEY,meta['certificate_der_sha256']))
        worker=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.03},daemon=True)
        worker.start();self.addCleanup(server.server_close);self.addCleanup(worker.join,3)
        self.addCleanup(server.shutdown)
        raw,sig=signed(event())
        resolver=socket.getaddrinfo
        def dns(name,*a,**k):
            if name==relay.PRIVATE_HOST:return resolver('127.0.0.1',*a,**k)
            return resolver(name,*a,**k)
        def send(credential,hostname=relay.PRIVATE_HOST):
            app=relay.LiveWebhookRelay(public_host=HOST,grant=credential,certificate=(p/CERTIFICATE).read_bytes(),
                    certificate_sha256=meta['certificate_pem_sha256'])
            env={'wsgi.url_scheme':'https','HTTP_HOST':HOST,'PATH_INFO':PATH,'REQUEST_METHOD':'POST',
                 'CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(len(raw)),'HTTP_STRIPE_SIGNATURE':sig,
                 'wsgi.input':io.BytesIO(raw)}
            seen=[]
            with patch.multiple(relay,PRIVATE_PORT=server.server_address[1],PRIVATE_HOST=hostname), \
                    patch('socket.getaddrinfo',side_effect=dns):
                response=b''.join(app(env,lambda s,h:seen.append(int(s[:3]))))
            self.assertEqual(response,b'')
            return seen[0]
        self.assertEqual(send('C'*43),403)
        self.assertEqual(send(grant,hostname='127.0.0.1'),503)
        self.assertEqual(f.count(),0)
        self.assertEqual(send(grant),204)
        self.assertEqual(f.count(),1)
