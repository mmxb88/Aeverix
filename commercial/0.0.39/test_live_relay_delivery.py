"""Synthetic, loopback-only rehearsal of one shared webhook and delivery inbox."""
from contextlib import closing
from hashlib import sha256
import sqlite3
import unittest

import test_live_browser_delivery
import test_live_private_start
from test_live_webhooks import NOW, SANDBOX, event, signed
from server.live_webhook_http import LiveWebhookEndpoint, PATH
from server.live_handoff import CANDIDATE_SHA256
from server.gateway import Budget


class HostedPathRehearsal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_browser_delivery.BrowserDeliveryTests.setUpClass()

    def test_signed_relay_enables_one_delivery_only_after_durable_receipt(self):
        browser = test_live_browser_delivery.BrowserDeliveryTests()
        browser.setUp()
        self.addCleanup(browser.doCleanups)
        browser.app.delivery.budget = Budget(identity=12)
        inbox = browser.pay.inbox
        # The reused browser fixture seeds a receipt for standalone tests.
        # Remove it from this disposable SQLite file before any network step.
        with closing(sqlite3.connect(inbox.path)) as db, db:
            db.execute('DELETE FROM receipts')

        private = test_live_private_start.LivePrivateStartTests()
        private.setUp()
        self.addCleanup(private.doCleanups)
        # The relay accepts a DNS origin without a port. Browser TLS uses an ephemeral port.
        private.receiver = LiveWebhookEndpoint(inbox, test_live_private_start.HOST, clock=lambda: NOW)
        invoice = event('invoice.paid', 'evt_A', 'in_A')
        private.raw, private.signature = signed(invoice)
        private.server()

        def rows():
            with closing(sqlite3.connect(inbox.path)) as db:
                return db.execute('SELECT kind, object_id FROM receipts').fetchall()

        session = browser.login()
        license_path = '/v1/live/license'
        headers = {'Cookie': session, 'Origin': browser.f.origin}
        self.assertEqual(rows(), [])
        self.assertEqual(browser.request('POST', license_path, headers=headers)[0], 403)
        self.assertEqual(private.req(signature=signed(invoice, key=SANDBOX)[1])[0], 400)
        self.assertEqual(rows(), [])
        self.assertEqual(browser.pay.rows(), 0)

        for _ in range(2):
            self.assertEqual(private.req(path=PATH)[0], 204)
        self.assertEqual(rows(), [('invoice.paid', 'in_A')])
        license_token = browser.issue(session)
        self.assertEqual(browser.issue(session), license_token)
        self.assertEqual(browser.pay.rows(), 1)
        download_headers = {'Cookie': session, 'X-Aevrix-License': license_token}
        code, _, archive = browser.request('GET', '/v1/live/download', headers=download_headers)
        self.assertEqual(code, 200)
        self.assertEqual(sha256(archive).hexdigest(), CANDIDATE_SHA256)
        browser.directory.disable(browser.subject)
        self.assertEqual(browser.request('GET', '/v1/live/download', headers=download_headers)[0], 401)
        self.assertEqual(browser.request('POST', '/v1/live/checkout', headers=headers)[0], 404)
