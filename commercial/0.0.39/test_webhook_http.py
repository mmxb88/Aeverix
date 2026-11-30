import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing

from server.webhooks import Inbox, MAX_BODY
from server.webhook_http import WebhookEndpoint
from test_webhooks import NOW, SECRET, event, signed


class WebhookHTTPTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'inbox'
        self.inbox = Inbox.create(self.path)
        self.app = WebhookEndpoint(self.inbox, SECRET, 'example.test', clock=lambda: NOW)

    def send(self, obj=None, **changes):
        raw, sig = signed(event() if obj is None else obj)
        env = {'wsgi.url_scheme':'https', 'HTTP_HOST':'example.test', 'PATH_INFO':'/v1/stripe/webhook',
               'REQUEST_METHOD':'POST', 'CONTENT_TYPE':'application/json', 'CONTENT_LENGTH':str(len(raw)),
               'HTTP_STRIPE_SIGNATURE':sig, 'wsgi.input':io.BytesIO(raw)}
        env.update(changes)
        seen = []
        body = b''.join(self.app(env, lambda status, headers: seen.append((status, dict(headers)))))
        self.assertEqual(len(seen), 1)
        self.assertEqual(body, b'')
        self.assertEqual(seen[0][1]['Cache-Control'], 'no-store')
        status = int(seen[0][0].split()[0])
        if status == 204:
            self.assertNotIn('Content-Length', seen[0][1])
        else:
            self.assertEqual(seen[0][1]['Content-Length'], '0')
        return status

    def count(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT count(*) FROM receipts').fetchone()[0]

    def test_commit_before_ack_and_duplicate(self):
        self.assertEqual(self.send(), 204)
        self.assertEqual(self.count(), 1)
        self.app = WebhookEndpoint(Inbox(self.path), SECRET, 'example.test', clock=lambda: NOW)
        self.assertEqual(self.send(), 204)
        self.assertEqual(self.count(), 1)

    def test_ignored_signed_event(self):
        self.assertEqual(self.send(dict(event(), type='invoice.created')), 204)
        self.assertEqual(self.count(), 0)

    def test_untrusted_scheme_and_host(self):
        self.assertEqual(self.send(**{'wsgi.url_scheme':'http','HTTP_X_FORWARDED_PROTO':'https'}), 400)
        self.assertEqual(self.send(HTTP_HOST='other.test'), 400)
        self.assertEqual(self.count(), 0)

    def test_only_route_and_method(self):
        self.assertEqual(self.send(PATH_INFO='/v1/license'), 404)
        self.assertEqual(self.send(REQUEST_METHOD='GET'), 405)
        self.assertEqual(self.count(), 0)

    def test_ambiguous_framing_refused(self):
        for key in ('HTTP_TRANSFER_ENCODING','HTTP_CONTENT_LENGTH','HTTP_CONTENT_ENCODING',
                    'HTTP_ORIGIN','HTTP_CONTENT_TYPE','QUERY_STRING','SCRIPT_NAME'):
            with self.subTest(key=key): self.assertEqual(self.send(**{key:'x'}), 400)
        self.assertEqual(self.count(), 0)

    def test_body_bounds_and_short_read(self):
        for size in ('', '0', '-1', '01', '1,2', '1'*20):
            self.assertEqual(self.send(CONTENT_LENGTH=size), 400)
        self.assertEqual(self.send(CONTENT_LENGTH=str(MAX_BODY+1)), 413)
        self.assertEqual(self.send(**{'wsgi.input':io.BytesIO(b'')}), 400)
        self.assertEqual(self.send(CONTENT_TYPE='text/plain'), 415)
        self.assertEqual(self.count(), 0)

    def test_raw_signature_and_live_mode(self):
        raw, sig = signed(event())
        self.assertEqual(self.send(HTTP_STRIPE_SIGNATURE='invalid'), 400)
        self.assertEqual(self.send(HTTP_STRIPE_SIGNATURE=sig, CONTENT_LENGTH=str(len(raw)+1),
                                   **{'wsgi.input':io.BytesIO(raw+b' ')}), 400)
        self.assertEqual(self.send(dict(event(), livemode=True)), 400)
        self.assertEqual(self.count(), 0)

    def test_storage_failure_retry(self):
        with patch.object(self.inbox, '_connect', side_effect=sqlite3.OperationalError('private detail')):
            self.assertEqual(self.send(), 503)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.send(), 204)
        self.assertEqual(self.count(), 1)

    def test_capacity_and_worker_refusal(self):
        self.assertEqual(self.send(), 204)
        with patch('server.webhooks.MAX_RECEIPTS', 1):
            self.assertEqual(self.send(), 204)
            self.assertEqual(self.send(event('evt_new','cs_test_new')), 503)
        self.app.slots.acquire(); self.app.slots.acquire()
        try: self.assertEqual(self.send(), 503)
        finally: self.app.slots.release(); self.app.slots.release()
        self.assertEqual(self.count(), 1)

    def test_constructor_guards(self):
        for secret, host, workers in [('bad','example.test',2),(SECRET,'https://example.test',2),
                                      (SECRET,'example.test',0),(SECRET,'example.test',5)]:
            with self.assertRaises(ValueError): WebhookEndpoint(self.inbox, secret, host, workers=workers)

    def test_loopback_tls_roundtrip(self):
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
                env = super().get_environ()
                env['wsgi.url_scheme'] = 'https'
                env['HTTPS'] = 'on'
                return env

            def log_message(self, *args):
                pass

        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, '127.0.0.1')])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-datetime.timedelta(minutes=5))
                .not_valid_after(now+datetime.timedelta(hours=1))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]), critical=False)
                .sign(key, hashes.SHA256()))
        ca = self.path.with_name('ca.pem'); private = self.path.with_name('tls.key')
        ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        private.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        private.chmod(0o600)
        with make_server('127.0.0.1', 0, self.app, handler_class=TLSHandler) as server:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(ca, private)
            original = server.get_request

            def accept():
                sock, addr = original()
                try:
                    sock.settimeout(3)
                    return context.wrap_socket(sock, server_side=True), addr
                except BaseException:
                    sock.close(); raise

            server.get_request = accept
            server.set_app(WebhookEndpoint(self.inbox, SECRET, f'127.0.0.1:{server.server_port}', clock=lambda: NOW))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                trust = ssl.create_default_context(cafile=str(ca))
                raw, sig = signed(event())
                for signature, status in ((sig, 204), (sig, 204), ('invalid', 400)):
                    conn = http.client.HTTPSConnection('127.0.0.1', server.server_port, timeout=3, context=trust)
                    try:
                        conn.request('POST', '/v1/stripe/webhook', raw,
                                     {'Content-Type':'application/json', 'Stripe-Signature':signature})
                        response = conn.getresponse()
                        self.assertEqual(response.status, status)
                        self.assertEqual(response.read(), b'')
                    finally:
                        conn.close()
                self.assertEqual(self.count(), 1)
            finally:
                server.shutdown(); thread.join(3)
            self.assertFalse(thread.is_alive())
