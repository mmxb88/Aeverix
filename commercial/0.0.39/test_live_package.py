import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from build_live_package import PINS, build, digest, write_candidate
from live_license_guard import LIVE_DOMAIN
from server.beta import b64
from server.live_license import _public_hex


class LivePackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/'source'; self.source.mkdir()
        for name in PINS:
            shutil.copyfile(Path(__file__).with_name(name), self.source/name)

    def test_reproducible_exact_allowlist_and_manifest(self):
        first = build(self.source)
        (self.source/'server').mkdir(); (self.source/'server'/'secret.py').write_text('fixture')
        (self.source/'private.key').write_text('fixture')
        self.assertEqual(first, build(self.source))
        with zipfile.ZipFile(io.BytesIO(first)) as z:
            self.assertEqual(set(z.namelist()), set(PINS)|{'README-LIVE.md','MANIFEST.sha256'})
            self.assertIsNone(z.testzip())
            for row in z.read('MANIFEST.sha256').decode().splitlines():
                sha, name = row.split('  '); self.assertEqual(digest(z.read(name)), sha)

    def test_changed_missing_or_symlink_source_denied(self):
        p = self.source/'advisor.py'; original = p.read_bytes()
        p.write_bytes(original+b' ')
        with self.assertRaises(ValueError): build(self.source)
        p.unlink()
        with self.assertRaises(OSError): build(self.source)
        target = self.root/'copy'; target.write_bytes(original); p.symlink_to(target)
        with self.assertRaises(ValueError): build(self.source)

    def test_private_non_overwriting_output(self):
        out = self.root/'package.zip'; data = build(self.source)
        write_candidate(out, data)
        self.assertEqual(out.read_bytes(), data)
        if os.name == 'posix': self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError): write_candidate(out, b'bad')
        self.assertEqual(out.read_bytes(), data)
        if os.name == 'posix':
            bad = self.root/'public'; bad.mkdir(mode=0o755)
            with self.assertRaises(ValueError): write_candidate(bad/'x.zip', data)

    def test_extracted_client_executes_with_live_token(self):
        dest = self.root/'client'; dest.mkdir()
        with zipfile.ZipFile(io.BytesIO(build(self.source))) as z: z.extractall(dest)
        self.assertFalse((dest/'server').exists())
        key = Ed25519PrivateKey.generate(); now = int(time.time())
        trust = dict(public_key_hex=_public_hex(key),customer_id='cus_A',subscription_id='sub_A',price_id='price_A',live_mode=True)
        claims = dict(customer_id='cus_A',subscription_id='sub_A',price_id='price_A',live_mode=True,issued_at=now-1,expires_at=now+300)
        raw = json.dumps(claims,separators=(',',':')).encode()
        lic = self.root/'lic'; lic.write_text(b64(raw)+'.'+b64(key.sign(LIVE_DOMAIN+raw)))
        cfg = self.root/'trust'; cfg.write_text(json.dumps(trust))
        data = self.root/'input'; data.write_text(json.dumps([dict(workload='arithmetic',agents=32,environment='fixture',revision='r',trial=str(i),vcpu=1,memory_mib=512,attempted=100,completed=100,elapsed_ms=1000,p99_ms=10,peak_mib=100,oom=False,outputs_verified=True) for i in range(3)]))
        command = [sys.executable,'-B',str(dest/'live_advisor.py'),str(data),'--workload','arithmetic','--agents','32','--license-file',str(lic),'--trust-config',str(cfg)]
        r = subprocess.run(command,cwd=dest,capture_output=True,text=True,timeout=10)
        self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(json.loads(r.stdout)['matching_trials'],3)
        cfg.write_text(json.dumps(dict(trust,live_mode=False)))
        r = subprocess.run(command,cwd=dest,capture_output=True,text=True,timeout=10)
        self.assertEqual(r.returncode,3,r.stderr); self.assertEqual(r.stdout,'')

    def test_cli_emits_only_candidate_metadata(self):
        out = self.root/'candidate.zip'
        p = subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('build_live_package.py')),'--output',str(out)],capture_output=True,text=True,timeout=10)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout),dict(status='candidate_built',sha256=digest(out.read_bytes()),bytes=out.stat().st_size,published=False))
