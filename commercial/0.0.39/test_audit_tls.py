"""Actual loopback TLS, audited WSGI, synthetic entitlement and archive."""
import datetime
import hashlib
import ipaddress
import json
import ssl
import tempfile
import threading
import time
import unittest
import urllib.error
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from wsgiref.simple_server import WSGIRequestHandler, make_server

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa
from cryptography.x509.oid import NameOID
from license_guard import verify
from remote_client import Client
from server.audit import Audit, AuditError
from server.beta import Beta, Evidence
from server.gateway import Gateway
from server.invitations import Invitations


class QuietTLSHandler(WSGIRequestHandler):
    def get_environ(self):
        env = super().get_environ()
        if isinstance(self.connection, ssl.SSLSocket):
            env['HTTPS'] = 'on'
        return env

    def log_message(self, *args):
        pass


class AuditTLSTests(unittest.TestCase):
    def test_tls_activation_download_denial_and_audit_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = root / 'registry.db'
            Invitations.create(db)
            store = Invitations.enable_audit(db, Audit(b'a' * 32))
            token = store.issue('cus_test', 'sub_test', 600)
            now = int(time.time())
            evidence = Evidence('cus_test', 'sub_test', 'in_test', 'price_test',
                                False, True, True, True, False, False,
                                now - 60, now + 3600, now)
            archive = b'synthetic audit TLS fixture'
            digest = hashlib.sha256(archive).hexdigest()
            beta = Beta(ed25519.Ed25519PrivateKey.generate(), 'price_test', [],
                        lambda c, s: replace(evidence, observed_at=int(time.time())),
                        archive, digest, registry=store)
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, '127.0.0.1')])
            date = datetime.datetime.now(datetime.timezone.utc)
            cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                    .public_key(key.public_key()).serial_number(x509.random_serial_number())
                    .not_valid_before(date - datetime.timedelta(minutes=1))
                    .not_valid_after(date + datetime.timedelta(hours=1))
                    .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
                    .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
                    .sign(key, hashes.SHA256()))
            ca = root / 'ca.pem'
            private = root / 'tls.key'
            ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            ca.chmod(0o600)
            private.chmod(0o600)
            with make_server('127.0.0.1', 0, lambda e, s: [], handler_class=QuietTLSHandler) as http:
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                context.load_cert_chain(ca, private)
                original = http.get_request

                def accept():
                    sock, addr = original()
                    sock.settimeout(3)
                    try:
                        return context.wrap_socket(sock, server_side=True), addr
                    except BaseException:
                        sock.close()
                        raise

                http.get_request = accept
                origin = f'https://127.0.0.1:{http.server_port}'
                http.set_app(Gateway(beta, origin))
                cfg = root / 'connection.json'
                cfg.write_text(json.dumps({'origin': origin, 'trust': beta.trust('cus_test', 'sub_test')}))
                cfg.chmod(0o600)
                lic, out = root / 'license.txt', root / 'download.zip'
                client = Client(cfg, cafile=ca)
                thread = threading.Thread(target=http.serve_forever, daemon=True)
                thread.start()
                try:
                    with patch('remote_client.ARCHIVE_SHA256', digest):
                        client.activate(token, lic)
                        verify(lic.read_text().strip(), beta.trust('cus_test', 'sub_test'))
                        client.download(token, lic, out)
                        self.assertEqual(out.read_bytes(), archive)
                        self.assertEqual(store.audit_checkpoint()[0], 3)
                        initial = lic.read_bytes()
                        with patch.object(store.audit, 'append', side_effect=AuditError('synthetic disk error')):
                            with self.assertRaises(urllib.error.HTTPError) as error:
                                client.activate(token, lic)
                            self.assertEqual(error.exception.code, 503)
                            self.assertEqual(lic.read_bytes(), initial)
                        self.assertEqual(store.audit_checkpoint()[0], 3)
                        evidence = replace(evidence, refunded=True)
                        with self.assertRaises(urllib.error.HTTPError) as error:
                            client.download(token, lic, out)
                        self.assertEqual(error.exception.code, 403)
                        self.assertEqual(out.read_bytes(), archive)
                        self.assertTrue(store.revoke('sub_test'))
                        with self.assertRaises(urllib.error.HTTPError) as error:
                            client.activate(token, lic)
                        self.assertEqual(error.exception.code, 401)
                        self.assertEqual(lic.read_bytes(), initial)
                        self.assertEqual(store.audit_checkpoint()[0], 5)
                finally:
                    http.shutdown()
                    thread.join(3)
                self.assertFalse(thread.is_alive())
