import json
import os
import unittest
from unittest.mock import patch

from server.beta import Denied
from server.onboard import prepare, publish
from server.delivery import Claims
import test_commercial_app


class OnboardTests(unittest.TestCase):
    def setUp(self):
        self.a = test_commercial_app.CommercialAppTests()
        self.a.setUp()
        self.addCleanup(self.a.doCleanups)
        self.f = self.a.f
        root = self.f.root
        directory = root/'onboard-grants'; directory.mkdir(mode=0o700)
        self.claims = Claims(directory, lambda: self.f.now)
        self.bundle, self.config, self.cap = [root/n for n in ('bundle','client-config','capability')]

    def prepare(self, **kw):
        prepare(self.a.gateway,self.claims,self.bundle,'cs_test_Replay','cus_Replay','sub_Replay',**kw)

    def publish(self):
        publish(self.a.gateway,self.claims,self.bundle,self.config,self.cap)

    def test_prepare_publish_and_claim(self):
        self.prepare(); self.publish()
        bundle=json.loads(self.bundle.read_text())
        self.assertEqual(json.loads(self.config.read_text()),bundle['connection'])
        self.assertEqual(self.cap.read_text().strip(),bundle['capability'])
        self.assertNotIn(bundle['grant']['plan']['token'],self.config.read_text()+self.cap.read_text())
        self.assertEqual(self.f.calls,[])
        self.f.queue()
        token=self.claims.claim(self.cap.read_text().strip(),self.f.inbox,self.f.store,self.f.get,'price_Replay','prod_Replay')
        self.assertEqual(token,bundle['grant']['plan']['token'])
        self.assertEqual(self.f.store.audit_checkpoint()[0],1)
        if os.name=='posix':
            for path in (self.bundle,self.config,self.cap,*self.claims.directory.iterdir()):
                self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_retry_same_bundle_no_overwrite(self):
        self.prepare(); self.publish()
        before=[p.read_bytes() for p in (self.bundle,self.config,self.cap)]
        self.publish()
        with self.assertRaises(Denied): self.prepare()
        self.assertEqual(before,[p.read_bytes() for p in (self.bundle,self.config,self.cap)])
        self.assertEqual(len(list(self.claims.directory.iterdir())),1)

    def test_partial_publication_recoverable(self):
        self.prepare()
        from server.onboard import _publish
        def fail_last(path, raw):
            if path==self.cap: raise OSError('fixture')
            return _publish(path,raw)
        with patch('server.onboard._publish',side_effect=fail_last):
            with self.assertRaises(OSError): self.publish()
        self.assertTrue(self.config.exists()); self.assertFalse(self.cap.exists())
        self.publish(); self.assertTrue(self.cap.exists())
        self.assertEqual(len(list(self.claims.directory.iterdir())),1)

    def test_conflict_preserves_existing(self):
        self.prepare()
        self.config.write_bytes(b'other'); self.config.chmod(0o600)
        with self.assertRaises(Denied): self.publish()
        self.assertEqual(self.config.read_bytes(),b'other'); self.assertFalse(self.cap.exists())

    def test_expiry_and_tampering(self):
        self.prepare(ttl=10)
        self.f.now+=10
        with self.assertRaises(Denied): self.publish()
        self.f.now-=10
        bundle=json.loads(self.bundle.read_text()); bundle['connection']['origin']='https://wrong.test'
        self.bundle.write_text(json.dumps(bundle))
        with self.assertRaises(Denied): self.publish()
        self.assertEqual(list(self.claims.directory.iterdir()),[])

    def test_aliases_and_invalid_identity(self):
        with self.assertRaises(Denied):
            prepare(self.a.gateway,self.claims,self.bundle,'cs_live_Replay','cus_Replay','sub_Replay')
        self.prepare()
        with self.assertRaises(Denied):
            publish(self.a.gateway,self.claims,self.bundle,self.config,self.config)
        self.assertFalse(self.config.exists())
        self.assertEqual(list(self.claims.directory.iterdir()),[])
