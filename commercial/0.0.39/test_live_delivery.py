import json
import sqlite3
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from server.beta import Denied
from server.live_delivery import LiveDelivery
from server.live_license import LiveIssuer, _public_hex, verify_live
from server.live_transport import LiveUnavailable
from server.live_webhooks import LiveInbox
from test_live_license import fixture
from test_live_webhooks import OPTIONS, event, signed, NOW


class LiveDeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name)
        self.path = path/'delivery.db'
        self.inbox = LiveInbox.create(path/'receipts.db', **OPTIONS)
        self.fixture = fixture(int(time.time()))
        self.calls = []
        self.buyer = 'a'*64
        self.buyer_checks = []
        p = patch('server.live_transport.urllib.request.build_opener')
        self.opener = p.start().return_value
        self.addCleanup(p.stop)
        self.opener.open.side_effect = self.reply
        self.config = dict(signing_key=Ed25519PrivateKey.generate(),
                           sandbox_public_key_hex=_public_hex(Ed25519PrivateKey.generate()),
                           stripe_key='rk_live_fixture',
                           stripe_version='2026-09-30.preview',
                           price='price_A', product='prod_A')
        self.delivery = LiveDelivery.create(self.path, issuer=LiveIssuer(**self.config),
                                            authorize_buyer=self.authorize)
        self.order = dict(invoice='in_A', customer='cus_A', subscription='sub_A')
        self.assertEqual(self.inbox.receive(*signed(event('invoice.paid', 'evt_A', 'in_A')), now=NOW), 'queued')

    def authorize(self, invoice, customer, subscription, price):
        self.buyer_checks.append((invoice, customer, subscription, price))
        return self.buyer if (customer, subscription, price) == ('cus_A','sub_A','price_A') else None

    def reply(self, req, timeout):
        self.assertEqual(req.get_method(), 'GET')
        path = req.selector.split('?')[0]
        self.calls.append(path)
        m = MagicMock()
        m.__enter__.return_value.status = 200
        m.__enter__.return_value.read.return_value = json.dumps(self.fixture[path]).encode()
        return m

    def issue(self, **changes):
        return self.delivery.issue_from_paid_receipt(self.inbox, **dict(self.order, **changes))

    def rows(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT count(*) FROM delivery').fetchone()[0]

    def sql(self, query):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(query)

    def reopen(self):
        self.delivery = LiveDelivery(self.path, issuer=LiveIssuer(**self.config), authorize_buyer=self.authorize)
        self.inbox = LiveInbox(self.inbox.path, **OPTIONS)

    def test_commit_retry_and_reopen_return_same_bundle_but_fresh_entitlement(self):
        first = self.issue()
        self.assertTrue(verify_live(first['license'], first['trust'])['live_mode'])
        self.reopen()
        self.assertEqual(self.issue(), first)
        self.assertEqual(self.rows(), 1)
        self.assertEqual(len(self.calls), 10)
        self.assertEqual(self.buyer_checks, [('in_A','cus_A','sub_A','price_A')]*2)

    def test_aborted_sql_write_retries_once(self):
        self.sql("CREATE TRIGGER deny_commit BEFORE INSERT ON delivery BEGIN SELECT RAISE(ABORT, 'fixture'); END")
        with self.assertRaises(sqlite3.IntegrityError):
            self.issue()
        self.assertEqual(self.rows(), 0)
        self.sql("DROP TRIGGER deny_commit")
        self.reopen()
        first = self.issue()
        self.assertEqual(self.issue(), first)
        self.assertEqual(self.rows(), 1)

    def test_concurrent_retries_return_one_identical_committed_bundle(self):
        with ThreadPoolExecutor(max_workers=5) as pool:
            issued = list(pool.map(lambda _: self.issue(), range(5)))
        self.assertTrue(all(x == issued[0] for x in issued))
        self.assertEqual(self.rows(), 1)
        self.assertEqual(len(self.calls), 25)

    def test_denies_wrong_buyer_refs_and_other_principal_without_fetch(self):
        self.buyer = True
        with self.assertRaises(Denied): self.issue()
        self.buyer = 'a'*64
        for fields in ({'customer':'cus_B'}, {'subscription':'sub_B'}, {'invoice':'in_NO'}):
            with self.assertRaises(Denied): self.issue(**fields)
        self.assertEqual(self.calls, [])
        first = self.issue()
        self.buyer = 'b'*64
        with self.assertRaises(Denied): self.issue()
        self.assertEqual(len(self.calls), 5)
        self.buyer = 'a'*64
        self.assertEqual(self.issue(), first)

    def test_refund_dispute_unpaid_unavailable_fail_closed_for_saved_output(self):
        first = self.issue()
        for section, k, changed in (('/v1/charges/ch_A','amount_refunded',1),
                                    ('/v1/charges/ch_A','disputed',True),
                                    ('/v1/invoices/in_A','status','open')):
            old = self.fixture[section][k]
            self.fixture[section][k] = changed
            with self.assertRaises(Denied): self.issue()
            self.fixture[section][k] = old
        self.opener.open.side_effect = OSError('fixture unavailable')
        with self.assertRaises(LiveUnavailable): self.issue()
        self.opener.open.side_effect = self.reply
        self.assertEqual(self.issue(), first)

    def test_shortened_period_or_expiration_denies_replacement(self):
        first = self.issue()
        until = verify_live(first['license'], first['trust'])['expires_at']
        item = self.fixture['/v1/subscriptions/sub_A']['items']['data'][0]
        line = self.fixture['/v1/invoices/in_A']['lines']['data'][0]
        item['current_period_end'] = line['period']['end'] = until - 1
        with self.assertRaises(Denied): self.issue()
        item['current_period_end'] = line['period']['end'] = until + 3600
        with patch('time.time', return_value=until):
            with self.assertRaises(Denied): self.issue()
        self.assertEqual(self.rows(), 1)

    def test_refuses_mixed_store_signer_and_price(self):
        with self.assertRaises(ValueError):
            LiveDelivery(self.inbox.path, issuer=LiveIssuer(**self.config), authorize_buyer=self.authorize)
        for c in ({'price':'price_B'}, {'product':'prod_B'}, {'signing_key':Ed25519PrivateKey.generate()}):
            with self.assertRaises(ValueError):
                LiveDelivery(self.path, issuer=LiveIssuer(**dict(self.config,**c)), authorize_buyer=self.authorize)

    def test_altered_stored_record_refused(self):
        self.issue()
        self.sql("UPDATE delivery SET signature=zeroblob(64)")
        with self.assertRaises(Denied): self.issue()
        self.assertEqual(self.rows(),1)


if __name__ == '__main__':
    unittest.main()
