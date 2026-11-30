import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import DOMAIN, LicenseError
from live_license_guard import LIVE_DOMAIN, verify_live_files
from server.beta import b64
from server.live_license import _public_hex


class LiveAdvisorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ('advisor.py', 'live_advisor.py', 'license_guard.py', 'live_license_guard.py'):
            shutil.copyfile(Path(__file__).with_name(name), self.root/name)
        self.key = Ed25519PrivateKey.generate()
        self.now = int(time.time())
        self.trust = dict(public_key_hex=_public_hex(self.key), customer_id='cus_A', subscription_id='sub_A', price_id='price_A', live_mode=True)
        self.token = self.root/'lic'; self.config = self.root/'trust'; self.data = self.root/'data'
        self.data.write_text(json.dumps([dict(workload='arithmetic', agents=32, environment='fixture', revision='r', trial=str(i), vcpu=1, memory_mib=512, attempted=100, completed=100, elapsed_ms=1000, p99_ms=10, peak_mib=100, oom=False, outputs_verified=True) for i in range(3)]))
        self.write()

    def write(self, live=True, domain=None, expires=None):
        self.config.write_text(json.dumps(dict(self.trust, live_mode=live)))
        raw = json.dumps(dict(customer_id='cus_A', subscription_id='sub_A', price_id='price_A', live_mode=live, issued_at=self.now-100, expires_at=self.now+3600 if expires is None else expires), separators=(',', ':')).encode()
        domain = (LIVE_DOMAIN if live else DOMAIN) if domain is None else domain
        self.token.write_text(b64(raw)+'.'+b64(self.key.sign(domain+raw))+'\n')

    def run_cli(self, entry='live_advisor.py'):
        return subprocess.run([sys.executable, '-I', '-B', '-c', 'import sys; sys.path.insert(0, sys.argv.pop(1)); import runpy; runpy.run_path(sys.argv.pop(1), run_name="__main__")', str(self.root), str(self.root/entry), str(self.data), '--workload', 'arithmetic', '--agents', '32', '--license-file', str(self.token), '--trust-config', str(self.config)], cwd=self.root, capture_output=True, text=True, timeout=10)

    def denied(self, entry='live_advisor.py'):
        p = self.run_cli(entry); self.assertEqual(p.returncode, 3, p.stderr); self.assertEqual(p.stdout, '')

    def test_live_client_without_server(self):
        self.assertFalse((self.root/'server').exists())
        p = self.run_cli(); self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout); self.assertEqual(out['matching_trials'], 3)
        self.assertTrue(out['configurations'][0]['qualifies'])

    def test_sandbox_default_remains_sandbox(self):
        self.denied('advisor.py')
        self.write(live=False); p = self.run_cli('advisor.py'); self.assertEqual(p.returncode, 0, p.stderr)
        self.denied()

    def test_wrong_domain_and_identity(self):
        self.write(domain=DOMAIN); self.denied()
        self.write(); self.config.write_text(json.dumps(dict(self.trust, customer_id='cus_B'))); self.denied()

    def test_expired_denied_before_input(self):
        self.write(expires=self.now-1); self.data.unlink(); self.denied()

    def test_missing_malformed_oversized_files(self):
        self.token.unlink(); self.denied()
        self.write(); self.config.write_text('{"live_mode":true,"live_mode":false}'); self.denied()
        self.write(); self.token.write_text('x'*2051); self.denied()

    def test_valid_files_and_no_network_import(self):
        self.assertTrue(verify_live_files(self.token, self.config)['live_mode'])
        self.config.write_text(json.dumps(dict(self.trust, live_mode=1)))
        with self.assertRaises(LicenseError): verify_live_files(self.token, self.config)
