"""Loopback HTTPS renewal rehearsal with the original archive; no Stripe network."""
import copy
import json
import ssl
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from wsgiref.simple_server import make_server
from contextlib import closing

from cryptography.hazmat.primitives import serialization
from license_guard import LicenseError, verify
from remote_client import Client
from server.run import ARCHIVE_SHA256
from test_stripe_lookup import fixture
from test_audit_tls import QuietTLSHandler
import test_hosted
import test_remote_client


class HostedRenewalTests(unittest.TestCase):
    def test_renewal_after_expiry_with_real_tls_and_audit(self):
        f = test_hosted.HostedTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        root = f.path.parent
        now = [int(time.time())]
        initial_end = now[0] + 3600
        data = [fixture(now[0])]
        calls = []

        def factory(key, version):
            def get(path, query, timeout):
                calls.append((path, query))
                return copy.deepcopy(data[0][path])
            return get

        def denied(operation, status):
            with self.assertRaises(HTTPError) as error:
                operation()
            self.assertEqual(error.exception.code, status)
            error.exception.close()

        test_remote_client.RemoteTests.setUpClass()
        cert = test_remote_client.RemoteTests.cert
        key = test_remote_client.RemoteTests.key
        ca, private = root / 'ca.pem', root / 'tls.key'
        ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        ca.chmod(0o600); private.chmod(0o600)
        with make_server('127.0.0.1', 0, lambda e,s: [], handler_class=QuietTLSHandler) as http:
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
            f.config['origin'] = f'https://127.0.0.1:{http.server_port}'
            f.save()
            with patch('time.time', side_effect=lambda: now[0]):
                from server.hosted import build
                app = build(f.path, f.env, factory)
                http.set_app(app)
                trust = app.beta.trust('cus_test', 'sub_test')
                cfg = root / 'connection.json'
                cfg.write_text(json.dumps({'origin':f.config['origin'], 'trust':trust}))
                cfg.chmod(0o600)
                client = Client(cfg, cafile=ca)
                license_path, out = root / 'license.txt', root / 'download.zip'
                thread = threading.Thread(target=http.serve_forever, daemon=True)
                thread.start()
                try:
                    client.activate(f.token, license_path)
                    initial = license_path.read_bytes()
                    self.assertEqual(verify(initial.decode().strip(), trust)['expires_at'], initial_end)
                    client.download(f.token, license_path, out)
                    archive = out.read_bytes()
                    self.assertEqual(archive, Path(f.config['archive']).read_bytes())
                    self.assertEqual(len(calls), 10)
                    now[0] = initial_end + 1
                    denied(lambda:client.activate(f.token, license_path), 401)
                    self.assertEqual(len(calls), 10)
                    self.assertEqual(license_path.read_bytes(), initial)
                    with self.assertRaises(LicenseError):
                        client.download(f.token, license_path, out)
                    self.assertEqual(len(calls), 10)
                    renewed = f.store.rotate('sub_test', 86400)
                    data[0] = json.loads(json.dumps(fixture(now[0])).replace('in_test', 'in_renewed').replace('pi_test', 'pi_renewed').replace('ch_test', 'ch_renewed'))
                    renewal_end = initial_end + 30 * 86400
                    item = data[0]['/v1/subscriptions/sub_test']['items']['data'][0]
                    item.update(current_period_start=initial_end, current_period_end=renewal_end)
                    invoice = data[0]['/v1/invoices/in_renewed']
                    invoice['lines']['data'][0]['period'] = dict(start=initial_end, end=renewal_end)
                    invoice.update(billing_reason='subscription_cycle', status='open')
                    denied(lambda:client.activate(renewed, license_path), 403)
                    self.assertEqual(license_path.read_bytes(), initial)
                    self.assertEqual(len(calls), 12)
                    invoice['status'] = 'paid'
                    client.activate(renewed, license_path)
                    new = license_path.read_bytes()
                    self.assertNotEqual(new, initial)
                    claims = verify(new.decode().strip(), trust)
                    self.assertEqual(claims['issued_at'], now[0])
                    self.assertEqual(claims['expires_at'], now[0] + 86400)
                    self.assertEqual(len(calls), 17)
                    self.assertIn(('/v1/invoice_payments', {'invoice':'in_renewed', 'limit':2}), calls[12:])
                    client.download(renewed, license_path, out)
                    self.assertEqual(out.read_bytes(), archive)
                    data[0]['/v1/charges/ch_renewed']['amount_refunded'] = 100
                    denied(lambda:client.download(renewed, license_path, out), 403)
                    self.assertEqual(out.read_bytes(), archive)
                    self.assertEqual(len(calls), 27)
                    self.assertTrue(f.store.revoke('sub_test'))
                    denied(lambda:client.activate(renewed, license_path), 401)
                    self.assertEqual(license_path.read_bytes(), new)
                    self.assertEqual(len(calls), 27)
                    with closing(f.store._connect()) as db:
                        rows = db.execute('SELECT event,outcome FROM audit_v1 ORDER BY seq').fetchall()
                    self.assertEqual(rows, [('invite','allowed'), ('license_issue','allowed'),
                        ('download','allowed'), ('rotate','allowed'), ('license_issue','denied'),
                        ('license_issue','allowed'), ('download','allowed'), ('download','denied'),
                        ('revoke','allowed')])
                    self.assertEqual(f.store.audit_checkpoint()[0], 9)
                finally:
                    http.shutdown()
                    thread.join(3)
                self.assertFalse(thread.is_alive())
