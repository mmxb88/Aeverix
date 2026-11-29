import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from server.invitations import Invitations, MAX_TTL, MAX_BINDINGS
from server.beta import Beta, Denied
from server.admin import main
from test_beta import BetaTests
from activate import activate
from license_guard import verify
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'registry.db'
        self.now = 1000
        self.store = Invitations.create(self.path, lambda: self.now)

    def test_persistence_and_hash(self):
        token = self.store.issue('cus_test', 'sub_test', 20)
        self.assertEqual(Invitations(self.path, lambda:self.now).auth(token), ('cus_test','sub_test'))
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute('select digest from invitations').fetchone(), (hashlib.sha256(token.encode()).hexdigest(),))
        self.assertNotIn(token.encode(), self.path.read_bytes())
        if os.name == 'posix': self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        with self.assertRaises(FileExistsError): Invitations.create(self.path)

    def test_rotation_expiry_revocation(self):
        token = self.store.issue('cus_test', 'sub_test', 20)
        self.now += 20
        with self.assertRaises(Denied): self.store.auth(token)
        new = self.store.rotate('sub_test', 30)
        with self.assertRaises(Denied): self.store.auth(token)
        self.assertEqual(self.store.auth(new), ('cus_test','sub_test'))
        self.assertTrue(self.store.revoke('sub_test'))
        self.assertFalse(self.store.revoke('sub_test'))
        with self.assertRaises(Denied): self.store.auth(new)
        with self.assertRaises(Denied): self.store.rotate('sub_test',30)
        with self.assertRaises(sqlite3.IntegrityError): self.store.issue('cus_test','sub_test',30)

    def test_invalid_inputs(self):
        for ttl in (False,0,-1,MAX_TTL+1,1.5):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError): self.store.issue('cus_test','sub_test',ttl)
        for token in ('',None,'A'*42,'A'*43+'=', 'A'*42+'B'):
            with self.subTest(token=token), self.assertRaises(Denied): self.store.auth(token)
        with self.assertRaises(ValueError): self.store.issue('wrong','sub_test',10)
        with self.assertRaises(Denied): self.store.revoke('sub_missing')
        self.now = 0
        with self.assertRaises(ValueError): self.store.issue('cus_test','sub_test',10)

    def test_unique_and_concurrent(self):
        def issue(_):
            try: return self.store.issue('cus_test','sub_test',100)
            except sqlite3.IntegrityError: return None
        with ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(issue,range(32)))
        tokens=[x for x in results if x]
        self.assertEqual(len(tokens),1)
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(self.store.auth, tokens*32)), [('cus_test','sub_test')]*32)
        with self.assertRaises(sqlite3.IntegrityError): self.store.issue('cus_test','sub_other',100)
        with self.assertRaises(sqlite3.IntegrityError): self.store.issue('cus_other','sub_test',100)

    def test_private_files(self):
        if os.name != 'posix': self.skipTest('POSIX mode test')
        self.path.chmod(0o644)
        with self.assertRaises(ValueError): Invitations(self.path)
        self.path.chmod(0o600)
        link=self.path.with_name('link.db');link.symlink_to(self.path)
        with self.assertRaises(ValueError): Invitations(link)
        self.path.parent.chmod(0o755)
        with self.assertRaises(ValueError): Invitations(self.path)
        self.path.parent.chmod(0o700)

    def test_admin_no_token_in_output(self):
        path=self.path.with_name('admin.db');out=path.with_name('invite.txt')
        logs=StringIO()
        with redirect_stdout(logs),redirect_stderr(logs):
            self.assertEqual(main(['--db',str(path),'init']),0)
            self.assertEqual(main(['--db',str(path),'invite','--customer','cus_test','--subscription','sub_test','--output',str(out)]),0)
            token=out.read_text().strip()
            self.assertEqual(main(['--db',str(path),'rotate','--subscription','sub_test','--output',str(out)]),3)
            self.assertEqual(Invitations(path).auth(token),('cus_test','sub_test'))
            self.assertEqual(main(['--db',str(path),'revoke','--subscription','sub_test']),0)
        self.assertNotIn(token,logs.getvalue())
        if os.name == 'posix': self.assertEqual(out.stat().st_mode & 0o777,0o600)
        with self.assertRaises(Denied): Invitations(path).auth(token)

    def test_capacity(self):
        # Populate synthetic rows in one transaction to exercise the cap.
        with sqlite3.connect(self.path) as db:
            db.executemany('insert into invitations values(?,?,?,?,?,NULL)',[(f'sub_{i}',f'cus_{i}',f'{i+1:064x}',1,2000) for i in range(MAX_BINDINGS)])
        with self.assertRaises(ValueError): self.store.issue('cus_other','sub_other',10)


class RegistryHTTPTests(unittest.TestCase):
    # Reuse the original actual HTTP fixture without inheriting all legacy tests.
    setUp=BetaTests.setUp
    tearDown=BetaTests.tearDown
    req=BetaTests.req

    def test_existing_client_and_revocation(self):
        with tempfile.TemporaryDirectory() as d:
            store=Invitations.create(Path(d)/'registry.db',lambda:self.now)
            token=store.issue('cus_test','sub_test',86400)
            self.beta.registry=store;self.beta.bindings={}
            trust=Path(d)/'trust.json';out=Path(d)/'license.txt'
            trust.write_text(json.dumps(self.beta.trust('cus_test','sub_test')))
            activate(self.url+'/v1/license',token,trust,out)
            lic=out.read_text().strip()
            self.assertEqual(self.req('/v1/download',token=token,license=lic)[:2],(200,self.archive))
            rotated=store.rotate('sub_test',86400)
            self.assertEqual(self.req('/v1/download',token=token,license=lic)[0],401)
            self.assertEqual(self.req('/v1/download',token=rotated,license=lic)[0],200)
            self.e=replace(self.e,refunded=True)
            self.assertEqual(self.req('/v1/download',token=rotated,license=lic)[0],403)
            self.e=replace(self.e,refunded=False)
            self.assertTrue(store.revoke('sub_test'))
            self.assertEqual(self.req('/v1/license','POST',rotated)[0],401)
            self.assertEqual(self.req('/v1/download',token=rotated,license=lic)[0],401)
            self.assertEqual(verify(lic,self.beta.trust('cus_test','sub_test'),self.now)['subscription_id'],'sub_test')

    def test_revoke_during_lookup(self):
        with tempfile.TemporaryDirectory() as d:
            store=Invitations.create(Path(d)/'registry.db',lambda:self.now)
            token=store.issue('cus_test','sub_test',86400)
            self.beta.registry=store;self.beta.bindings={}
            def lookup(c,s):
                store.revoke(s)
                return self.e
            self.beta.lookup=lookup
            self.assertEqual(self.req('/v1/license','POST',token)[:2],(403,b''))

    def test_registry_unavailable_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'registry.db';store=Invitations.create(path,lambda:self.now)
            token=store.issue('cus_test','sub_test',86400)
            self.beta.registry=store;self.beta.bindings={}
            path.unlink()
            self.assertEqual(self.req('/v1/license','POST',token)[:2],(503,b''))
            self.assertFalse(path.exists())

# Avoid unittest discovery of imported legacy TestCase a second time.
del BetaTests
