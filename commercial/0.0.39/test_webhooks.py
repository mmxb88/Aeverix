import concurrent.futures
from contextlib import closing
import hashlib
import hmac
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from server.webhooks import Inbox, Rejected, authenticate

NOW = 1795943706
SECRET = 'whsec_synthetic_test_secret'


def event(eid='evt_fixture', oid='cs_test_fixture'):
    return {'object':'event', 'id':eid, 'type':'checkout.session.completed', 'livemode':False,
            'data':{'object':{'object':'checkout.session', 'id':oid, 'livemode':False}}}


def signed(obj, ts=NOW):
    raw = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
    mac = hmac.new(SECRET.encode(), str(ts).encode()+b'.'+raw, hashlib.sha256).hexdigest()
    return raw, f't={ts},v1={mac}'


class WebhookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'inbox.db'
        self.inbox = Inbox.create(self.path)

    def receive(self, obj, ts=NOW):
        return self.inbox.receive(*signed(obj, ts), SECRET, now=NOW)

    def test_receipt_survives_reopen_and_duplicate(self):
        self.assertEqual(self.receive(event()), 'queued')
        self.inbox = Inbox(self.path)
        self.assertEqual(self.receive(event()), 'duplicate')
        self.assertEqual(self.receive(event('evt_other')), 'duplicate')
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT * FROM receipts').fetchall(), [('evt_fixture','checkout.session.completed','cs_test_fixture',NOW)])

    def test_tamper_and_bad_secret(self):
        raw, sig = signed(event())
        for body, secret in [(raw+b' ',SECRET),(raw,'whsec_another_synthetic_secret')]:
            with self.assertRaises(Rejected): self.inbox.receive(body,sig,secret,now=NOW)

    def test_signature_window_and_rotation(self):
        for ts in (NOW-301,NOW+301):
            with self.assertRaises(Rejected): self.receive(event(),ts)
        raw, sig = signed(event())
        self.assertEqual(self.inbox.receive(raw,sig+',v1='+'0'*64,SECRET,now=NOW),'queued')
        with self.assertRaises(Rejected): self.inbox.receive(raw,sig+f',t={NOW}',SECRET,now=NOW)

    def test_live_and_connected_rejected(self):
        for changes in ({'livemode':True},{'account':'acct_other'},{'context':'acct_other'}):
            with self.assertRaises(Rejected): self.receive(dict(event(),**changes))
        obj = event(); obj['data']['object']['livemode'] = True
        with self.assertRaises(Rejected): self.receive(obj)

    def test_invoice_and_ignored_events(self):
        obj = event(); obj['type']='invoice.paid'; obj['data']['object']={'object':'invoice','id':'in_fixture','livemode':False}
        self.assertEqual(self.receive(obj),'queued')
        self.assertEqual(self.receive(dict(event('evt_ignored'),type='invoice.created')),'ignored')

    def test_conflicting_identifier(self):
        self.receive(event())
        with self.assertRaises(Rejected): self.receive(event(oid='cs_test_other'))

    def test_malformed_duplicate_keys_and_limits(self):
        for raw in (b'{',b'{"id":"evt_a","id":"evt_b"}',b' '*262145):
            with self.assertRaises(Rejected): self.receive(raw)
        obj = event(); obj['data']['object']['id']='cs_live_fixture'
        with self.assertRaises(Rejected): self.receive(obj)

    def test_concurrent_receipt(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results=list(pool.map(lambda _: self.receive(event()),range(20)))
        self.assertEqual(results.count('queued'),1)
        self.assertEqual(results.count('duplicate'),19)

    def test_capacity_and_missing_db_fail_closed(self):
        self.receive(event())
        with patch('server.webhooks.MAX_RECEIPTS',1):
            self.assertEqual(self.receive(event()),'duplicate')
            with self.assertRaises(sqlite3.OperationalError): self.receive(event('evt_new','cs_test_new'))
        self.path.unlink()
        with self.assertRaises(FileNotFoundError): self.receive(event())
        self.assertFalse(self.path.exists())

    @unittest.skipUnless(os.name=='posix','POSIX permissions')
    def test_permissions(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError): Inbox(self.path)
