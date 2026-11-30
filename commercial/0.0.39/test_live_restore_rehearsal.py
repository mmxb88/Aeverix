"""Synthetic offline proof only: one quiescent consistent snapshot, no release API."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest

from server.checkout_binding import AuthenticatedBuyer
from server.live_buyer_identity import LiveBuyerDirectory, VerifiedSubject
from server.live_delivery import LiveDelivery
from server.live_gateway import LiveGateway
from server.live_webhooks import LiveInbox
import test_live_gateway
from test_live_webhooks import OPTIONS, event, signed, NOW


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(sources, root):
    root.mkdir(mode=0o700)
    for name, path in sources.items():
        dst = root / name
        dst.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as src, \
             closing(sqlite3.connect(dst)) as out:
            src.backup(out)
    manifest = {name: digest(root / name) for name in sorted(sources)}
    raw = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    (root/'manifest.json').touch(mode=0o600, exist_ok=False)
    (root/'manifest.json').write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def verify_snapshot(root, names, expected_sha256):
    raw = (root / 'manifest.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError('snapshot does not match independent checkpoint')
    actual = json.loads(raw)
    if set(actual) != set(names):
        raise ValueError('snapshot set does not match')
    for name, sha in actual.items():
        path = root / name
        if digest(path) != sha:
            raise ValueError('snapshot file does not match')
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)) as db:
            if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('database consistency check failed')


class LiveRestoreRehearsal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_live_gateway.LiveGatewayTests.setUpClass()

    def setUp(self):
        f = self.f = test_live_gateway.LiveGatewayTests()
        f.setUp()
        self.addCleanup(f.doCleanups)

    def test_restore_quiescent_checkpoint_preserves_purchase_and_revocation(self):
        f = self.f
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            policy = dict(issuer='https://identity.example.invalid', audience='fixture', key=secrets.token_bytes(32))
            subject = VerifiedSubject(policy['issuer'], policy['audience'], 'synthetic-subject')
            directory = LiveBuyerDirectory.create(root/'buyer.db', **policy)
            mark = directory.principal(subject)
            directory.enrol(subject, 'cus_A', read_customer=lambda cid: {
                'id': cid, 'object': 'customer', 'livemode': True,
                'metadata': {'aevrix_principal': mark},
            })
            buyer = directory.resolve(subject)
            # Use the real buyer directory outcome before creating a checkout.
            f.subject = buyer
            f.checkout.config['authenticate'] = lambda: buyer
            from server.checkout_binding import CheckoutBinding
            f.checkout.path = root/'checkout-new.db'
            f.checkout.binding = CheckoutBinding.create(f.checkout.path, **f.checkout.config)
            f.checkout.binding.start(f.checkout.create)

            def recover_app(paths, inbox, identity):
                return LiveGateway(external_origin=f.origin,
                                   source=Path(test_live_gateway.__file__).parent,
                                   paths=paths, issuer=f.i, inbox=inbox,
                                   validate_bearer=lambda t: identity.resolve(subject) if t==f.auth else None,
                                   checkout_get=f.checkout.paid, items_get=f.checkout.items)

            f.http.set_app(recover_app((f.checkout.path, f.payment.path), f.payment.inbox, directory))
            token = f.issue()
            ok, headers, payload = f.request('GET','/v1/live/download', token=token)
            self.assertEqual(ok, 200)
            self.assertEqual(hashlib.sha256(payload).hexdigest(), headers['X-Archive-SHA256'])
            sources = {'checkout.db': f.checkout.path, 'receipts.db': f.payment.inbox.path,
                       'delivery.db': f.payment.path, 'buyer.db': directory.path}
            # No concurrent request/writer is scheduled during either fixture capture.
            old = root/'previous'
            snapshot(sources, old)
            LiveDelivery(f.payment.path, issuer=f.i,
                         authorize_buyer=lambda *a: buyer.principal).revoke_subscription('sub_A')
            good = root/'current'
            checkpoint = snapshot(sources, good)
            with self.assertRaisesRegex(ValueError, 'independent checkpoint'):
                verify_snapshot(old, sources, checkpoint)
            verify_snapshot(good, sources, checkpoint)

            buyer_db = LiveBuyerDirectory(good/'buyer.db', **policy)
            self.assertIsInstance(buyer_db.resolve(subject), AuthenticatedBuyer)
            self.assertEqual(buyer_db.resolve(subject), buyer)
            inbox = LiveInbox(good/'receipts.db', **OPTIONS)
            self.assertEqual(inbox.receive(*signed(event('invoice.paid','evt_A','in_A')),now=NOW), 'duplicate')
            f.http.set_app(recover_app((good/'checkout.db', good/'delivery.db'), inbox, buyer_db))
            self.assertEqual(f.request('GET','/v1/live/download',token=token)[0],403)
            self.assertEqual(f.request('POST','/v1/live/license')[0],403)
            with closing(sqlite3.connect(good/'delivery.db')) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM delivery').fetchone(), (1,))

    def test_restore_rejects_mixed_generation_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = self.f.payment.path
            good = root/'current'
            checkpoint = snapshot({'delivery.db': p}, good)
            with closing(sqlite3.connect(good/'delivery.db')) as db, db:
                db.execute('CREATE TABLE unrelated_fixture (marker TEXT)')
            with self.assertRaisesRegex(ValueError, 'snapshot file'):
                verify_snapshot(good, {'delivery.db'}, checkpoint)
