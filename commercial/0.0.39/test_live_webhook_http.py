import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from server.live_webhook_http import LiveWebhookEndpoint, PATH
from server.live_webhooks import LiveInbox, MAX_BODY
from test_live_webhooks import NOW, OPTIONS, SANDBOX, event, signed


class LiveWebhookHTTPTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'live.db'
        self.inbox = LiveInbox.create(self.path, **OPTIONS)
        self.app = LiveWebhookEndpoint(self.inbox, 'live.example.invalid', clock=lambda: NOW)

    def invoke(self, value=None, key=None, **overrides):
        raw, sig = signed(event() if value is None else value, **({} if key is None else {'key': key}))
        env = {'wsgi.url_scheme': 'https', 'HTTP_HOST': 'live.example.invalid',
               'PATH_INFO': PATH, 'REQUEST_METHOD': 'POST', 'CONTENT_TYPE': 'application/json',
               'CONTENT_LENGTH': str(len(raw)), 'HTTP_STRIPE_SIGNATURE': sig,
               'wsgi.input': io.BytesIO(raw)}
        env.update(overrides)
        calls = []
        body = b''.join(self.app(env, lambda status, headers: calls.append((status, dict(headers)))))
        self.assertEqual(len(calls), 1)
        status, headers = calls[0]
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(body, b'')
        return int(status.split()[0]), headers

    def count(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT count(*) FROM receipts').fetchone()[0]

    def test_committed_receipt_and_duplicate_after_restart(self):
        status, headers = self.invoke()
        self.assertEqual(status, 204)
        self.assertNotIn('Content-Length', headers)
        self.assertEqual(self.count(), 1)
        self.app = LiveWebhookEndpoint(LiveInbox(self.path, **OPTIONS), 'live.example.invalid', clock=lambda: NOW)
        self.assertEqual(self.invoke()[0], 204)
        self.assertEqual(self.count(), 1)

    def test_other_product_and_bad_signature(self):
        e = event(); e['data']['object']['metadata']['project'] = 'taskora'
        self.assertEqual(self.invoke(e)[0], 204)
        self.assertEqual(self.invoke(key=SANDBOX)[0], 400)
        e = event(); e['livemode'] = False
        self.assertEqual(self.invoke(e)[0], 400)
        self.assertEqual(self.count(), 0)

    def test_tls_host_path_method(self):
        cases = [({'wsgi.url_scheme': 'http', 'HTTP_X_FORWARDED_PROTO': 'https'}, 400),
                 ({'HTTP_HOST': 'wrong.invalid'}, 400),
                 ({'PATH_INFO': '/v1/stripe/webhook'}, 404),
                 ({'REQUEST_METHOD': 'GET'}, 405)]
        for fields, expected in cases:
            self.assertEqual(self.invoke(**fields)[0], expected)
        self.assertEqual(self.count(), 0)

    def test_ambiguous_framing_and_media(self):
        for name in ('HTTP_TRANSFER_ENCODING', 'HTTP_CONTENT_LENGTH', 'HTTP_CONTENT_ENCODING', 'HTTP_ORIGIN', 'HTTP_CONTENT_TYPE', 'QUERY_STRING', 'SCRIPT_NAME'):
            self.assertEqual(self.invoke(**{name: 'x'})[0], 400)
        self.assertEqual(self.invoke(CONTENT_TYPE='text/plain')[0], 415)
        self.assertEqual(self.count(), 0)

    def test_body_bounds_and_short_read(self):
        for length in ('0', '-1', '01', 'x', ''):
            self.assertEqual(self.invoke(CONTENT_LENGTH=length)[0], 400)
        self.assertEqual(self.invoke(CONTENT_LENGTH=str(MAX_BODY+1))[0], 413)
        self.assertEqual(self.invoke(**{'wsgi.input': io.BytesIO(b'x')})[0], 400)
        self.assertEqual(self.count(), 0)

    def test_capacity_and_storage_retry(self):
        self.app.slots.acquire(); self.app.slots.acquire()
        try:
            status, headers = self.invoke()
            self.assertEqual((status, headers['Retry-After']), (503, '1'))
        finally:
            self.app.slots.release(); self.app.slots.release()
        with patch.object(self.inbox, 'receive', side_effect=sqlite3.OperationalError('fixture')):
            status, headers = self.invoke()
            self.assertEqual((status, headers['Retry-After']), (503, '1'))
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.invoke()[0], 204)
        self.assertEqual(self.count(), 1)

    def test_constructor_rejects_wrong_inbox_and_worker_count(self):
        with self.assertRaises(ValueError): LiveWebhookEndpoint(object(), 'live.example.invalid')
        for count in (0, 5, True):
            with self.assertRaises(ValueError): LiveWebhookEndpoint(self.inbox, 'live.example.invalid', workers=count)
