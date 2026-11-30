import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from server.beta import Denied
from server.live_handoff import save, private_seed, CANDIDATE_SHA256, main
from server.live_license import verify_live
from server.live_transport import LiveUnavailable
import test_live_fulfillment as fixtures


@unittest.skipUnless(os.name == 'posix', 'private POSIX handoff')
class LiveHandoffTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.LiveFulfillmentTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.fixture.receive()
        self.output = self.fixture.inbox.path.with_name('handoff.json')

    def save(self, **kw):
        return save(self.fixture.inbox, self.fixture.issuer, output=self.output,
                    **dict(self.fixture.kw, **kw))

    def test_private_bundle_verified_and_no_secrets(self):
        result = self.save()
        self.assertEqual(result, dict(status='private_handoff_saved', archive_sha256=CANDIDATE_SHA256, delivered=False))
        data = json.loads(self.output.read_bytes())
        self.assertEqual(set(data), {'format','archive_sha256','license','trust'})
        self.assertTrue(verify_live(data['license'], data['trust'])['live_mode'])
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('rk_live_', self.output.read_text())
        self.assertFalse(list(self.output.parent.glob('.handoff-*')))

    def test_no_overwrite_or_symlink_output(self):
        self.output.write_text('original')
        with self.assertRaises(FileExistsError): self.save()
        self.assertEqual(self.output.read_text(), 'original')
        self.output.unlink(); self.output.symlink_to(self.output.parent/'missing')
        with self.assertRaises(FileExistsError): self.save()
        self.assertFalse(self.fixture.calls)

    def test_payment_or_ownership_failure_leaves_no_output(self):
        with self.assertRaises(Denied): self.save(ownership_confirmed=False)
        self.fixture.data['/v1/charges/ch_A']['amount_refunded'] = 1
        with self.assertRaises(Denied): self.save()
        self.assertFalse(self.output.exists())

    def test_candidate_mismatch_denied_before_network(self):
        with patch('server.live_handoff.build', return_value=b'wrong'):
            with self.assertRaises(ValueError): self.save()
        self.assertFalse(self.fixture.calls)
        self.assertFalse(self.output.exists())

    def test_network_failure_and_retry(self):
        original = self.fixture.opener.open.side_effect
        self.fixture.opener.open.side_effect = OSError('fixture')
        with self.assertRaises(LiveUnavailable): self.save()
        self.assertFalse(self.output.exists())
        self.fixture.opener.open.side_effect = original
        self.assertEqual(self.save()['status'], 'private_handoff_saved')

    def test_private_seed_and_output_permissions(self):
        seed = self.output.parent/'seed'; seed.write_bytes(b'x'*32); seed.chmod(0o600)
        self.assertEqual(private_seed(seed), b'x'*32)
        seed.chmod(0o644)
        with self.assertRaises(ValueError): private_seed(seed)
        seed.chmod(0o600); link = seed.with_name('link'); link.symlink_to(seed)
        with self.assertRaises(OSError): private_seed(link)
        public = seed.parent/'public'; public.mkdir(mode=0o755)
        self.output = public/'handoff'
        with self.assertRaises(ValueError): self.save()
        self.assertFalse(self.fixture.calls)

    def test_link_failure_cleans_temporary_file_and_retry(self):
        with patch('server.live_handoff.os.link', side_effect=OSError('fixture')):
            with self.assertRaises(OSError): self.save()
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.output.parent.glob('.handoff-*')))
        self.assertEqual(self.save()['status'], 'private_handoff_saved')
