import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from io import StringIO
from urllib.error import HTTPError
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from activate import activate
from license_guard import verify, LicenseError
from server.beta import Beta, Evidence, make_server
from server.invitations import Invitations
from server.key_rotation import generate, prepare_trust, fingerprint, public_hex, main
from server.run import load_private_key


class RotationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.old = Ed25519PrivateKey.generate()
        self.trust = dict(public_key_hex=public_hex(self.old), customer_id='cus_test', subscription_id='sub_test', price_id='price_test', live_mode=False)
        self.source = self.write('trust.json', json.dumps(self.trust).encode())
        self.new = self.root/'new.key'; self.metadata = generate(self.new)
        self.target = self.root/'new-trust.json'

    def write(self, name, data):
        p = self.root/name; p.write_bytes(data); p.chmod(0o600); return p

    def prepare(self, source=None, target=None, **kwargs):
        return prepare_trust(source or self.source, target or self.target, kwargs.get('public',self.metadata['public_key_hex']), kwargs.get('digest',self.metadata['sha256']))

    def test_generated_key_usable_and_exclusive(self):
        self.assertEqual(public_hex(load_private_key(self.new)), self.metadata['public_key_hex'])
        self.assertEqual(len(self.new.read_bytes()),32)
        self.assertEqual(self.metadata['sha256'],fingerprint(self.metadata['public_key_hex']))
        before=self.new.read_bytes()
        with self.assertRaises(FileExistsError): generate(self.new)
        self.assertEqual(self.new.read_bytes(),before)
        if os.name=='posix': self.assertEqual(self.new.stat().st_mode & 0o777,0o600)

    def test_trust_preserves_identity_and_https_origin(self):
        cfg={'origin':'https://example.test','trust':self.trust}
        p=self.write('https.json',json.dumps(cfg).encode()); original=p.read_bytes()
        self.prepare(p)
        expected={'origin':cfg['origin'],'trust':dict(self.trust,public_key_hex=self.metadata['public_key_hex'])}
        self.assertEqual(json.loads(self.target.read_bytes()),expected)
        self.assertEqual(p.read_bytes(),original)

    def test_reject_unverified_or_same_key(self):
        for public,digest in [(self.metadata['public_key_hex'],'0'*64),('0'*64,'0'*64),(self.trust['public_key_hex'],fingerprint(self.trust['public_key_hex'])),('bad','0'*64)]:
            with self.subTest(public=public),self.assertRaises(ValueError): self.prepare(public=public,digest=digest)
        self.assertFalse(self.target.exists())

    def test_reject_ambiguous_live_and_bad_origin(self):
        invalid=[b'{"public_key_hex":"x","public_key_hex":"y"}',json.dumps(dict(self.trust,live_mode=True)).encode(),json.dumps({'origin':'http://example.test','trust':self.trust}).encode(),b'[]',b' '*4097]
        for raw in invalid:
            self.source.write_bytes(raw)
            with self.subTest(raw=raw[:30]),self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.target.exists())

    def test_refuse_overwrite_symlink_and_permissions(self):
        before=self.source.read_bytes()
        with self.assertRaises(FileExistsError): self.prepare(target=self.source)
        self.target.symlink_to(self.source)
        with self.assertRaises(ValueError): self.prepare()
        self.assertEqual(self.source.read_bytes(),before)
        self.target.unlink()
        if os.name=='posix':
            self.source.chmod(0o644)
            with self.assertRaises(ValueError): self.prepare()

    def test_cli_no_private_seed_or_identity(self):
        out,err=StringIO(),StringIO(); path=self.root/'cli.key'
        with redirect_stdout(out),redirect_stderr(err):
            self.assertEqual(main(['generate','--output',str(path)]),0)
            self.assertEqual(main(['prepare-trust','--source',str(self.source),'--output',str(self.target),'--public-key',self.metadata['public_key_hex'],'--sha256',self.metadata['sha256']]),0)
            self.assertEqual(main(['generate','--output',str(path)]),3)
        self.assertNotIn(path.read_bytes().hex(),out.getvalue()+err.getvalue())
        self.assertNotIn('cus_test',out.getvalue()+err.getvalue())
        self.assertEqual(len(out.getvalue().splitlines()),2)

    def test_restart_renewal_and_revocation(self):
        registry=Invitations.create(self.root/'registry.db'); invitation=registry.issue('cus_test','sub_test',300)
        archive=Path(__file__).with_name('professional-original.zip').read_bytes(); sha=hashlib.sha256(archive).hexdigest()
        state={'refunded':False}; start=int(time.time())
        def lookup(c,s): return Evidence(c,s,'in_test','price_test',False,True,True,True,state['refunded'],False,start-60,start+3600,int(time.time()))
        @contextmanager
        def running(key):
            beta=Beta(key,'price_test',[],lookup,archive,sha,registry=Invitations(registry.path))
            with make_server(beta) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                try: yield beta,f'http://127.0.0.1:{server.server_port}/v1/license'
                finally: server.shutdown(); thread.join(3)
        old_license=self.root/'old.license'; new_license=self.root/'new.license'
        with running(self.old) as (_,url): activate(url,invitation,self.source,old_license)
        old_raw=old_license.read_bytes(); old_token=old_raw.decode().strip(); self.prepare()
        new_trust=json.loads(self.target.read_bytes())
        with running(load_private_key(self.new)) as (beta,url):
            with self.assertRaises(LicenseError): activate(url,invitation,self.source,old_license)
            self.assertEqual(old_license.read_bytes(),old_raw)
            with self.assertRaises(LicenseError): beta.download('cus_test','sub_test',old_token)
            activate(url,invitation,self.target,new_license)
            new_token=new_license.read_text().strip(); verify(new_token,new_trust)
            self.assertEqual(beta.download('cus_test','sub_test',new_token),archive)
            with self.assertRaises(LicenseError): verify(new_token,self.trust)
            with self.assertRaises(LicenseError): verify(old_token,new_trust)
            verify(old_token,self.trust) # Old offline trust is not remotely revocable.
            state['refunded']=True
            with self.assertRaises(HTTPError): activate(url,invitation,self.target,new_license)
            self.assertEqual(new_license.read_text().strip(),new_token)
            state['refunded']=False; registry.revoke('sub_test')
            with self.assertRaises(HTTPError): activate(url,invitation,self.target,new_license)
            self.assertEqual(new_license.read_text().strip(),new_token)

if __name__=='__main__': unittest.main()
