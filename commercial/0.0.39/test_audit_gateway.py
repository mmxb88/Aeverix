import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from license_guard import verify
from server.audit import Audit, AuditError
from server.beta import Beta, Evidence, make_server
from server.gateway import Budget, Gateway
from server.invitations import Invitations


class AuditGatewayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'db'
        self.now = 1700000000
        self.clock = lambda: self.now
        Invitations.create(self.path, self.clock)
        self.store = Invitations.enable_audit(self.path, Audit(b'a'*32), self.clock)
        self.token = self.store.issue('cus_a', 'sub_a', 60)
        self.evidence = Evidence('cus_a', 'sub_a', 'in_a', 'price_a', False, True,
                                 True, True, False, False, self.now-1, self.now+300, self.now)
        self.archive = b'synthetic archive'
        self.beta = Beta(Ed25519PrivateKey.generate(), 'price_a', [],
                         lambda c,s: self.evidence, self.archive,
                         hashlib.sha256(self.archive).hexdigest(), self.clock, registry=self.store)
        self.gateway = Gateway(self.beta, 'https://example.test')

    def request(self, route='/v1/license', token=None, license=None):
        env = {'wsgi.url_scheme': 'https', 'HTTP_HOST': 'example.test',
               'PATH_INFO': route, 'REQUEST_METHOD': 'POST' if route == '/v1/license' else 'GET',
               'HTTP_AUTHORIZATION': 'Bearer ' + (self.token if token is None else token)}
        if license is not None:
            env['HTTP_X_AEVRIX_LICENSE'] = license
        replies = []
        body = b''.join(self.gateway(env, lambda status, headers: replies.append((status, dict(headers)))))
        self.assertEqual(len(replies), 1)
        return int(replies[0][0].split()[0]), body

    def test_signed_license_download_and_refund(self):
        status, body = self.request()
        self.assertEqual(status, 200)
        license = json.loads(body)['license']
        verify(license, self.beta.trust('cus_a', 'sub_a'), self.now)
        self.assertEqual(self.request('/v1/download', license=license), (200, self.archive))
        self.evidence = replace(self.evidence, refunded=True)
        self.assertEqual(self.request('/v1/download', license=license), (403, b''))
        with self.store._write() as db:
            rows = db.execute('SELECT event,outcome,subject FROM audit_v1 ORDER BY seq').fetchall()
        self.assertEqual([r[:2] for r in rows], [('invite','allowed'), ('license_issue','allowed'), ('download','allowed'), ('download','denied')])
        self.assertEqual({r[2] for r in rows}, {self.store.audit.subject('sub_a')})

    def test_audit_failure_never_delivers_license(self):
        with patch.object(self.store.audit, 'append', side_effect=AuditError('test failure')):
            self.assertEqual(self.request(), (503, b''))
        self.assertEqual(self.store.audit_checkpoint()[0], 1)
        self.assertEqual(self.request()[0], 200)

    def test_revoked_or_rate_limited_requests_do_not_fill_chain(self):
        self.gateway = Gateway(self.beta, 'https://example.test', budget=Budget(total=60, identity=1))
        for _ in range(8):
            self.assertEqual(self.request(token='A'*43), (401, b''))
        self.assertEqual(self.store.audit_checkpoint()[0], 1)
        self.assertEqual(self.request()[0], 200)
        for _ in range(8):
            self.assertEqual(self.request(), (429, b''))
        self.assertEqual(self.store.audit_checkpoint()[0], 2)
        self.store.revoke('sub_a')
        self.assertEqual(self.request(), (401, b''))
        self.assertEqual(self.store.audit_checkpoint()[0], 3)

    def test_capacity_refusal_and_revocation(self):
        with patch('server.audit.MAX_EVENTS', 2), patch('server.audit.REVOCATION_RESERVE', 1):
            self.assertEqual(self.request(), (503, b''))
            self.assertTrue(self.store.revoke('sub_a'))
            self.assertEqual(self.store.audit_checkpoint()[0], 2)

    def test_legacy_loopback_refuses_audited_registry(self):
        with self.assertRaises(ValueError):
            make_server(self.beta)

    def test_stale_legacy_registry_cannot_skip_audit(self):
        path = self.path.parent / 'legacy'
        legacy = Invitations.create(path, self.clock)
        token = legacy.issue('cus_b', 'sub_b', 60)
        Invitations.enable_audit(path, Audit(b'b'*32), self.clock)
        with self.assertRaises(AuditError):
            legacy.record_access('license_issue', 'sub_b', 'allowed', token, ('cus_b', 'sub_b'))
