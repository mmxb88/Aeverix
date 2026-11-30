import hashlib
import hmac
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch
from server.live_webhooks import LiveInbox, Rejected

NOW = 1795990000
SECRET = 'whsec_'+'L'*32
SANDBOX = 'whsec_'+'S'*32
OPTIONS = dict(price='price_A', secret=SECRET, sandbox_secret_sha256=hashlib.sha256(SANDBOX.encode()).hexdigest())


def event(kind='checkout.session.completed', eid='evt_A', oid='cs_live_A'):
    metadata = dict(project='aevrix', price_id='price_A')
    if kind == 'invoice.paid':
        obj = dict(object='invoice', id=oid, livemode=True, parent=dict(type='subscription_details', subscription_details=dict(metadata=metadata)))
    else:
        obj = dict(object='checkout.session', id=oid, livemode=True, metadata=metadata)
    return dict(object='event', id=eid, type=kind, livemode=True, data=dict(object=obj))


def signed(value, key=SECRET, timestamp=NOW):
    raw = value if type(value) is bytes else json.dumps(value).encode()
    stamp = str(timestamp)
    mac = hmac.new(key.encode(), stamp.encode()+b'.'+raw, hashlib.sha256).hexdigest()
    return raw, 't='+stamp+',v1='+mac


class LiveWebhookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'live.db'
        self.inbox = LiveInbox.create(self.path, **OPTIONS)

    def receive(self, value, **kw):
        return self.inbox.receive(*signed(value, **kw), now=NOW)

    def rows(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT event_id, kind, object_id FROM receipts ORDER BY event_id').fetchall()

    def test_checkout_invoice_and_restart(self):
        self.assertEqual(self.receive(event()), 'queued')
        self.assertEqual(self.receive(event('invoice.paid','evt_B','in_A')), 'queued')
        self.inbox = LiveInbox(self.path, **OPTIONS)
        self.assertEqual(self.receive(event()), 'duplicate')
        self.assertEqual(len(self.rows()), 2)

    def test_other_products_ignored(self):
        for key, value in [('project','taskora'),('price_id','price_other')]:
            e = event(); e['data']['object']['metadata'][key] = value
            self.assertEqual(self.receive(e), 'ignored')
        e = event('invoice.paid','evt_B','in_A')
        e['data']['object']['parent']['subscription_details']['metadata'] = {}
        self.assertEqual(self.receive(e), 'ignored')
        self.assertEqual(self.rows(), [])

    def test_mixed_mode_denied(self):
        for value in (False, 1, None):
            for target in ('event','object'):
                e = event(); (e if target == 'event' else e['data']['object'])['livemode'] = value
                with self.assertRaises(Rejected): self.receive(e)
        with self.assertRaises(Rejected): self.receive(event(oid='cs_test_A'))
        self.assertEqual(self.rows(), [])

    def test_invalid_signature_and_stale(self):
        with self.assertRaises(Rejected): self.receive(event(), key=SANDBOX)
        with self.assertRaises(Rejected): self.receive(event(), timestamp=NOW-301)
        raw, sig = signed(event())
        with self.assertRaises(Rejected): self.inbox.receive(raw+b' ', sig, now=NOW)
        self.assertEqual(self.rows(), [])

    def test_context_and_duplicate_json_refused(self):
        e = event(); e['account'] = 'acct_other'
        with self.assertRaises(Rejected): self.receive(e)
        with self.assertRaises(Rejected): self.receive(b'{"livemode":true,"livemode":false}')

    def test_duplicate_conflict_and_object_dedup(self):
        self.assertEqual(self.receive(event()), 'queued')
        self.assertEqual(self.receive(event(eid='evt_B')), 'duplicate')
        with self.assertRaises(Rejected): self.receive(event(oid='cs_live_B'))
        self.assertEqual(len(self.rows()), 1)

    def test_concurrent_receipts(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.receive(event()), range(12)))
        self.assertEqual(results.count('queued'), 1)
        self.assertEqual(results.count('duplicate'), 11)

    def test_wrong_schema_price_and_secret_denied(self):
        with self.assertRaises(ValueError): LiveInbox(self.path, **dict(OPTIONS, price='price_B'))
        with self.assertRaises(ValueError): LiveInbox(self.path, **dict(OPTIONS, secret=SANDBOX))
        other = self.path.with_name('sandbox.db')
        with closing(sqlite3.connect(other)) as db, db: db.execute('PRAGMA user_version=1')
        other.chmod(0o600)
        with self.assertRaises(ValueError): LiveInbox(other, **OPTIONS)

    def test_capacity_failure_preserves_receipt(self):
        self.receive(event())
        with patch('server.live_webhooks.MAX_RECEIPTS', 1):
            with self.assertRaises(sqlite3.OperationalError): self.receive(event(eid='evt_B', oid='cs_live_B'))
            self.assertEqual(self.receive(event()), 'duplicate')
        self.assertEqual(len(self.rows()), 1)

    def test_unknown_event_ignored_only_after_signature(self):
        e = event('customer.subscription.updated')
        self.assertEqual(self.receive(e), 'ignored')
        with self.assertRaises(Rejected): self.receive(e, key=SANDBOX)
        self.assertEqual(self.rows(), [])
