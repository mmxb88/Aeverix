"""Local, synthetic webhook -> licence with a real private process outage/restart."""
from contextlib import closing
from hashlib import sha256
from multiprocessing import get_context
import sqlite3
import unittest
from unittest.mock import patch

import test_live_browser_delivery as browser_fixture
import test_live_private_start as relay_fixture
from server.live_handoff import CANDIDATE_SHA256
from server.live_private_start import PrivateLiveListener
from server.live_webhook_http import LiveWebhookEndpoint, PATH
from server.live_webhooks import LiveInbox
from test_live_webhooks import NOW, SANDBOX, event, signed


def _receiver(pipe, db, options, identity):
    try:
        app = LiveWebhookEndpoint(LiveInbox(db, **options), relay_fixture.HOST, clock=lambda: NOW)
        with PrivateLiveListener(('127.0.0.1', 0), receiver=app, grant=relay_fixture.GRANT,
                                 tls_identity=identity) as listener:
            pipe.send(listener.server_address[1])
            pipe.close()
            listener.serve_forever()
    finally:
        pipe.close()


class RelayRestartDeliveryTests(unittest.TestCase):
    def _start(self, db, options, identity):
        ctx = get_context('spawn')
        rx, tx = ctx.Pipe(duplex=False)
        process = ctx.Process(target=_receiver, args=(tx, db, options, identity))
        with rx, tx:
            process.start()
            self.addCleanup(self._stop, process)
            tx.close()
            self.assertTrue(rx.poll(10), 'private receiver failed to start')
            return process, rx.recv()

    @staticmethod
    def _stop(process):
        if process.is_alive():
            process.terminate()
        process.join(5)
        if process.is_alive():
            process.kill()
            process.join(5)

    def test_private_restart_preserves_one_receipt_and_one_verified_delivery(self):
        browser_fixture.BrowserDeliveryTests.setUpClass()
        browser = browser_fixture.BrowserDeliveryTests()
        browser.setUp()
        self.addCleanup(browser.doCleanups)
        private = relay_fixture.LivePrivateStartTests()
        private.setUp()
        self.addCleanup(private.doCleanups)
        invoice = event('invoice.paid', 'evt_A', 'in_A')
        private.raw, private.signature = signed(invoice)
        inbox = browser.pay.inbox
        with closing(sqlite3.connect(inbox.path)) as db, db:
            db.execute('DELETE FROM receipts')

        def receipts():
            with closing(sqlite3.connect(inbox.path)) as db:
                return db.execute('SELECT kind, object_id FROM receipts').fetchall()

        def relay(port, **kwargs):
            with patch('server.live_webhook_relay.PRIVATE_HOST', '127.0.0.1'), \
                 patch('server.live_webhook_relay.PRIVATE_PORT', port):
                return private.req(**kwargs)[0]

        from test_live_webhooks import OPTIONS
        session = browser.login()
        headers = {'Cookie': session, 'Origin': browser.f.origin}
        self.assertEqual(browser.request('POST', '/v1/live/license', headers=headers)[0], 403)
        first, port = self._start(inbox.path, OPTIONS, private.identity)
        self.assertEqual(relay(port, grant='C'*43), 403)
        self.assertEqual(relay(port, signature=signed(invoice, key=SANDBOX)[1]), 400)
        self.assertEqual(receipts(), [])
        self.assertEqual(relay(port, path=PATH), 204)
        self._stop(first)
        self.assertFalse(first.is_alive())
        self.assertEqual(relay(port), 503)
        self.assertEqual(receipts(), [('invoice.paid', 'in_A')])

        second, new_port = self._start(inbox.path, OPTIONS, private.identity)
        self.assertNotEqual(first.pid, second.pid)
        self.assertEqual(relay(new_port), 204)
        self.assertEqual(receipts(), [('invoice.paid', 'in_A')])
        license_token = browser.issue(session)
        self.assertEqual(browser.issue(session), license_token)
        self.assertEqual(browser.pay.rows(), 1)
        download = {'Cookie': session, 'X-Aevrix-License': license_token}
        status, _, archive = browser.request('GET', '/v1/live/download', headers=download)
        self.assertEqual((status, sha256(archive).hexdigest()), (200, CANDIDATE_SHA256))
        browser.directory.disable(browser.subject)
        self.assertEqual(browser.request('GET', '/v1/live/download', headers=download)[0], 401)
        self.assertEqual(browser.request('POST', '/v1/live/checkout', headers=headers)[0], 404)
