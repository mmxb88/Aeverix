"""Exercise the disarmed composition with real loopback HTTPS and SQLite."""
import sqlite3
import unittest
from contextlib import closing

from server.live_cutover_router import CHECKOUT, HEALTH, ClosedCutover
from server.live_webhook_http import LiveWebhookEndpoint, PATH
from test_live_webhooks import NOW, SANDBOX, event, signed
import test_live_browser_delivery


class CutoverRouterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_browser_delivery.BrowserDeliveryTests.setUpClass()

    def setUp(self):
        self.fixture = f = test_live_browser_delivery.BrowserDeliveryTests()
        f.setUp(); self.addCleanup(f.doCleanups)
        self.webhook = LiveWebhookEndpoint(f.pay.inbox, f.app.host, clock=lambda: NOW)
        self.router = ClosedCutover(f.app, self.webhook)
        f.f.http.set_app(self.router)

    def test_license_and_webhook_operate_with_checkout_closed(self):
        f = self.fixture
        self.assertEqual(f.request('GET', HEALTH)[0], 200)
        self.assertEqual(f.request('POST', CHECKOUT)[0], 503)
        self.assertEqual(f.pay.calls, [])
        raw, signature = signed(event('invoice.paid', 'evt_Cutover', 'in_Second'))
        headers = {'Content-Type':'application/json', 'Stripe-Signature':signature}
        self.assertEqual(f.request('POST', PATH, headers=headers, body=raw)[0], 204)
        self.assertEqual(f.request('POST', PATH, headers=headers, body=raw)[0], 204)
        with closing(sqlite3.connect(f.pay.inbox.path)) as db:
            self.assertEqual(db.execute('SELECT kind,object_id FROM receipts WHERE event_id=?',
                ('evt_Cutover',)).fetchall(), [('invoice.paid','in_Second')])
        session = f.login()
        license_token = f.issue(session)
        self.assertEqual(f.request('GET','/v1/live/download',
            headers={'Cookie':session,'X-Aevrix-License':license_token})[0], 200)
        self.assertEqual(f.request('POST', CHECKOUT,
            headers={'Cookie':session,'Origin':f.f.origin})[0], 503)

    def test_fails_closed_unknown_host_sandbox_signature_and_unexpected_paths(self):
        f = self.fixture
        raw, signature = signed(event('invoice.paid', 'evt_B', 'in_A'), key=SANDBOX)
        self.assertEqual(f.request('POST', PATH, headers={
            'Content-Type':'application/json','Stripe-Signature':signature},body=raw)[0],400)
        self.assertEqual(f.request('GET', HEALTH, headers={'Host':'elsewhere.invalid'})[0],400)
        self.assertEqual(f.request('GET', HEALTH+'?verbose=1')[0],400)
        self.assertEqual(f.request('GET', CHECKOUT)[0],405)
        self.assertEqual(f.request('POST','/v1/stripe/sandbox/webhook')[0],404)
        self.assertEqual(f.pay.calls,[])
        self.assertEqual(f.pay.rows(),0)

    def test_assembly_refuses_different_host_or_inbox(self):
        f = self.fixture
        with self.assertRaises(ValueError):
            ClosedCutover(f.app,LiveWebhookEndpoint(f.pay.inbox,'different.invalid'))
        from server.live_webhooks import LiveInbox
        from test_live_webhooks import OPTIONS
        other = LiveInbox.create(f.pay.inbox.path.with_name('wrong.sqlite'), **OPTIONS)
        with self.assertRaises(ValueError):
            ClosedCutover(f.app,LiveWebhookEndpoint(other,f.app.host))
