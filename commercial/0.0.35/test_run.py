import argparse
import os
import tempfile
import unittest
from pathlib import Path
from server.invitations import Invitations
from server.run import build, load_private_key

class RunTests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup)
        p=Path(self.d.name); key=p/'key';key.write_bytes(os.urandom(32));key.chmod(0o600)
        db=p/'db';Invitations.create(db)
        self.args=argparse.Namespace(db=db,signing_key=key,archive=Path(__file__).with_name('professional-original.zip'),price='price_test',product='prod_test',stripe_version='2026-09-30.preview',port=8787)
        self.env={'AEVRIX_STRIPE_TEST_KEY':'rk_test_synthetic'}
        self.calls=[]
    def factory(self,k,v):
        self.calls.append(v)
        def transport(*_):raise AssertionError('no network for config check')
        return transport
    def test_valid_config_no_network(self):
        beta=build(self.args,self.env,self.factory)
        self.assertEqual(beta.price,'price_test');self.assertEqual(len(self.calls),1)
        self.assertTrue(beta.registry.path.exists())
    def test_invalid_credentials(self):
        for key in ('','rk_live_fake','sk_test_fake','rk_test_'):
            with self.subTest(key=key),self.assertRaises(ValueError):build(self.args,{'AEVRIX_STRIPE_TEST_KEY':key},self.factory)
        self.assertEqual(self.calls,[])
    def test_reject_invalid_archive_key_and_port(self):
        p=Path(self.d.name)/'bad';p.write_bytes(b'invalid');p.chmod(0o600)
        for name,value in [('archive',p),('signing_key',p),('port',0),('port',65536)]:
            original=getattr(self.args,name);setattr(self.args,name,value)
            with self.subTest(name=name),self.assertRaises(ValueError):build(self.args,self.env,self.factory)
            setattr(self.args,name,original)
    def test_key_permissions(self):
        if os.name!='posix':self.skipTest('POSIX modes')
        self.args.signing_key.chmod(0o644)
        with self.assertRaises(ValueError):load_private_key(self.args.signing_key)
        self.args.signing_key.chmod(0o600)
        p=Path(self.d.name)/'link';p.symlink_to(self.args.signing_key)
        with self.assertRaises(ValueError):load_private_key(p)
