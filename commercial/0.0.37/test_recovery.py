import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from server.beta import Denied
from server.invitations import Invitations
from server.recovery import snapshot, restore_denied, main, validate


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.now=1000
        self.store=Invitations.create(self.root/'live.db',lambda:self.now)
        self.inv=self.root/'inventory.json';self.dest=self.root/'restored.db'

    def test_snapshot_has_no_credentials(self):
        token=self.store.issue('cus_A','sub_A',20)
        result=snapshot(self.store,self.inv);raw=self.inv.read_bytes()
        self.assertEqual(result,{'records':1,'sha256':hashlib.sha256(raw).hexdigest()})
        self.assertNotIn(token.encode(),raw);self.assertNotIn(hashlib.sha256(token.encode()).hexdigest().encode(),raw)
        self.assertEqual(self.store.auth(token),('cus_A','sub_A'))
        if os.name=='posix':self.assertEqual(self.inv.stat().st_mode & 0o777,0o600)

    def test_old_snapshot_never_reenables_tokens(self):
        a=self.store.issue('cus_A','sub_A',100);b=self.store.issue('cus_B','sub_B',100)
        self.store.revoke('sub_B');info=snapshot(self.store,self.inv)
        self.now+=1;self.store.revoke('sub_A');c=self.store.issue('cus_C','sub_C',100)
        self.assertEqual(restore_denied(self.inv,info['sha256'],self.dest,lambda:self.now),{'records':2,'revoked':2})
        restored=Invitations(self.dest,lambda:self.now)
        for token in (a,b,c):
            with self.assertRaises(Denied):restored.auth(token)
        for s in ('sub_A','sub_B'):
            with self.assertRaises(Denied):restored.rotate(s,100)
        with sqlite3.connect(self.dest) as db:self.assertEqual(db.execute('select subscription,revoked from invitations order by subscription').fetchall(),[('sub_A',1001),('sub_B',1000)])
        with self.assertRaises(sqlite3.IntegrityError):restored.issue('cus_A','sub_A',10)
        if os.name=='posix':self.assertEqual(self.dest.stat().st_mode & 0o777,0o600)

    def test_no_overwrite_or_symlink(self):
        info=snapshot(self.store,self.inv);old=self.inv.read_bytes()
        with self.assertRaises(FileExistsError):snapshot(self.store,self.inv)
        self.assertEqual(self.inv.read_bytes(),old)
        with self.assertRaises(FileExistsError):restore_denied(self.inv,info['sha256'],self.store.path,lambda:self.now)
        self.dest.symlink_to(self.store.path)
        with self.assertRaises(FileExistsError):restore_denied(self.inv,info['sha256'],self.dest,lambda:self.now)
        self.assertEqual(list(self.root.glob('.recovery-*')),[])

    def test_invalid_inventory_and_clock_fail_closed(self):
        self.store.issue('cus_A','sub_A',100);info=snapshot(self.store,self.inv)
        with self.assertRaises(ValueError):restore_denied(self.inv,'0'*64,self.dest,lambda:self.now)
        with self.assertRaises(ValueError):restore_denied(self.inv,info['sha256'],self.dest,lambda:self.now-1)
        body=json.loads(self.inv.read_bytes());body['records'].append(body['records'][0])
        raw=json.dumps(body).encode();self.inv.write_bytes(raw)
        with self.assertRaises(ValueError):restore_denied(self.inv,hashlib.sha256(raw).hexdigest(),self.dest,lambda:self.now)
        raw=b'{"schema":"aevrix.recovery.v1","schema":"aevrix.recovery.v1"}'
        self.inv.write_bytes(raw)
        with self.assertRaises(ValueError):restore_denied(self.inv,hashlib.sha256(raw).hexdigest(),self.dest,lambda:self.now)
        self.assertFalse(self.dest.exists())

    def test_concurrent_snapshots(self):
        def issue(i): self.store.issue(f'cus_{i}',f'sub_{i}',100)
        def capture(i):
            p=self.root/f'copy{i}.json';snapshot(self.store,p);return validate(json.loads(p.read_bytes()))
        with ThreadPoolExecutor(max_workers=4) as pool:
            tasks=[pool.submit(issue,i) for i in range(12)]; copies=[pool.submit(capture,i) for i in range(8)]
            for t in tasks:t.result()
            for c in copies:self.assertLessEqual(len(c.result()['records']),12)
        self.assertEqual(snapshot(self.store,self.inv)['records'],12)

    def test_cli_no_identifiers_in_report(self):
        real=Invitations.create(self.root/'actual.db');token=real.issue('cus_private','sub_private',100)
        logs=StringIO()
        with redirect_stdout(logs),redirect_stderr(logs):
            self.assertEqual(main(['snapshot','--db',str(real.path),'--output',str(self.inv)]),0)
            checksum=json.loads(logs.getvalue())['sha256']
            self.assertEqual(main(['restore-denied','--inventory',str(self.inv),'--sha256',checksum,'--output',str(self.dest)]),0)
        for secret in ('cus_private','sub_private',token):self.assertNotIn(secret,logs.getvalue())
        with self.assertRaises(Denied):Invitations(self.dest).auth(token)

    def test_private_paths(self):
        if os.name!='posix':self.skipTest('POSIX modes')
        info=snapshot(self.store,self.inv);self.inv.chmod(0o644)
        with self.assertRaises(ValueError):restore_denied(self.inv,info['sha256'],self.dest,lambda:self.now)
        self.inv.chmod(0o600);public=self.root/'public';public.mkdir(mode=0o755)
        with self.assertRaises(ValueError):snapshot(self.store,public/'inventory.json')
        link=self.root/'link.json';link.symlink_to(self.inv)
        with self.assertRaises(ValueError):restore_denied(link,info['sha256'],self.dest,lambda:self.now)
