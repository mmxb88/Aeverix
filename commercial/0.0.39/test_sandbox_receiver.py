"""Sandbox receiver configuration and end-to-end localhost TLS regression."""
import hashlib
import socket
import ssl
import threading
import unittest
import unittest.mock
import urllib.request

from server.sandbox_receiver import SERVICE, build_listener, private_ip, runtime_guard
from server.sandbox_receipt_handoff import relay_files
from test_sandbox_pilot import put
import test_sandbox_receipt_handoff
from test_webhooks import SECRET
import test_sandbox_acceptance


class RuntimeTests(unittest.TestCase):
    def test_render_guard_requires_exact_service_opt_in_and_mount(self):
        env={'RENDER':'true','RENDER_SERVICE_TYPE':'pserv','RENDER_SERVICE_ID':SERVICE,
             'AEVRIX_BOUND_SANDBOX':'1'}
        mount='18 22 0:29 / /var/data rw - ext4 /dev/fixture rw'
        runtime_guard(env,mount)
        for k in env:
            with self.assertRaises(ValueError):
                runtime_guard(dict(env,**{k:''}),mount)
        with self.assertRaises(ValueError): runtime_guard(env,mount.replace('/var/data','/tmp'))
        self.assertEqual(private_ip('10.0.0.20 fd00::abc 10.0.0.20'),'10.0.0.20')
        for bad in ('127.0.0.1', '8.8.8.8', '10.0.0.20 10.0.0.21'):
            with self.assertRaises(ValueError): private_ip(bad)

    def test_real_runtime_tls_commits_once(self):
        actual=urllib.request.build_opener
        f=test_sandbox_acceptance.OperatorAcceptanceTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.checkout()
        root=f.f.root
        relay=test_sandbox_receipt_handoff.SandboxRelayTests()
        relay.setUpClass()
        relay.setUp()
        self.addCleanup(relay.doCleanups)
        ca=put(root,'receiver.pem',relay.ca.read_bytes())
        put(root,'receiver.key',(relay.root/'tls.pem').read_bytes())
        put(root,'certificate.sha256',hashlib.sha256(ssl.PEM_cert_to_DER_cert(ca.read_text())).hexdigest().encode())
        put(root,'permit.json',relay.permit.read_bytes())
        with socket.socket() as bind:
            bind.bind(('127.0.0.1',0))
            port=bind.getsockname()[1]
        with build_listener(root,'127.0.0.1',f.key,SECRET,host='127.0.0.1',
                            port=port,clock=lambda:relay.clock)[0] as server:
            t=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
            t.start()
            try:
                with unittest.mock.patch('urllib.request.build_opener',new=actual):
                    for i in range(2):
                        relay_files(receiver_origin=f'https://127.0.0.1:{port}',cafile=ca,
                            body_path=relay.body,signature_path=relay.signature,
                            credential=relay.token,allow=True)
            finally:
                server.shutdown()
                t.join(3)
        with f.f.inbox._connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM receipts').fetchone(),(1,))
