"""Private one-shot TLS Sandbox probe. No public listener or Stripe writes."""
import argparse
from contextlib import contextmanager
import datetime
import getpass
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import secrets
import ssl
import stat
import sys
import tempfile
import threading
import warnings
from wsgiref.simple_server import WSGIRequestHandler, make_server

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from license_guard import ref, verify
from remote_client import Client
from server.audit import Audit
from server.audit_ops import write_new
from server.hosted import build
from server.invitations import Invitations
from server.run import ARCHIVE_SHA256
from server.stripe_lookup import StripeLookup, StripeTestGET, check


class QuietTLS(WSGIRequestHandler):
    def get_environ(self):
        env = super().get_environ()
        if isinstance(self.connection, ssl.SSLSocket):
            env['HTTPS'] = 'on'
        return env

    def log_message(self, *args):
        pass


def cert_for_loopback(cert, key):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, '127.0.0.1')])
    now = datetime.datetime.now(datetime.timezone.utc)
    public = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
              .public_key(private.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - datetime.timedelta(minutes=1))
              .not_valid_after(now + datetime.timedelta(hours=1))
              .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.IPv4Address('127.0.0.1'))]), False)
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
              .sign(private, hashes.SHA256()))
    write_new(cert, public.public_bytes(serialization.Encoding.PEM))
    write_new(key, private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))


@contextmanager
def listen(cert, key):
    with make_server('127.0.0.1', 0, lambda env, start: [], handler_class=QuietTLS) as http:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(cert, key)
        original = http.get_request
        def accept():
            sock, addr = original()
            try:
                sock.settimeout(3)
                return tls.wrap_socket(sock, server_side=True), addr
            except BaseException:
                sock.close()
                raise
        http.get_request = accept
        yield http


def run(parent, customer, subscription, price, product, version, stripe_key, transport_factory=StripeTestGET):
    if os.name != 'posix':
        raise ValueError('Run under Linux or Debian WSL2')
    for value, prefix in ((customer, 'cus_'), (subscription, 'sub_'), (price, 'price_'), (product, 'prod_')):
        if not ref(value, prefix):
            raise ValueError('invalid sandbox reference')
    if not stripe_key.startswith('rk_test_'):
        raise ValueError('restricted test key required')
    parent = parent.expanduser().absolute()
    if parent.is_symlink() or parent.resolve() != parent or str(parent).startswith('/mnt/'):
        raise ValueError('use a private native Linux filesystem')
    st = parent.stat()
    if st.st_uid != os.getuid() or not stat.S_ISDIR(st.st_mode) or st.st_mode & 0o077:
        raise ValueError('owner-only output directory required')
    get = transport_factory(stripe_key, version)
    def renewal_get(path, query, timeout):
        value = get(path, query, timeout)
        if path.startswith('/v1/invoices/'):
            check(value, billing_reason='subscription_cycle')
        return value
    # Validate the current real-time renewal before generating persistent local state.
    StripeLookup(renewal_get, price, product)(customer, subscription)
    audit_key, signing = secrets.token_bytes(32), secrets.token_bytes(32)
    root = Path(tempfile.mkdtemp(prefix='sandbox-', dir=parent))
    state, checkpoint_dir = root/'state', root/'checkpoint'
    state.mkdir(mode=0o700); checkpoint_dir.mkdir(mode=0o700)
    db, audit_file, sign_file = state/'registry.sqlite', state/'audit.key', state/'signing.key'
    cert, tlskey = root/'loopback.pem', root/'loopback.key'
    checkpoint = checkpoint_dir/'current'
    write_new(audit_file, audit_key); write_new(sign_file, signing)
    Invitations.create(db)
    store = Invitations.enable_audit(db, Audit(audit_key))
    invitation = store.issue(customer, subscription, 600)
    seq, mac = store.audit_checkpoint()
    write_new(checkpoint, f'aevrix.audit.checkpoint.v1 {seq} {mac}\n'.encode())
    cert_for_loopback(cert, tlskey)
    with listen(cert, tlskey) as http:
        external = f'https://127.0.0.1:{http.server_port}'
        cfg = root/'server.json'
        release = Path(__file__).with_name('professional-original.zip').resolve()
        write_new(cfg, json.dumps(dict(db=str(db), audit_key=str(audit_file), signing_key=str(sign_file),
            checkpoint=str(checkpoint), archive=str(release), price=price, product=product,
            stripe_version=version, origin=external)).encode())
        counts = [0]
        def counted(path, query, timeout):
            counts[0] += 1
            return renewal_get(path, query, timeout)
        app = build(cfg, {'AEVRIX_STRIPE_TEST_KEY': stripe_key}, lambda *_: counted)
        http.set_app(app)
        trust = app.beta.trust(customer, subscription)
        cfg_client = root/'client.json'
        write_new(cfg_client, json.dumps(dict(origin=external, trust=trust)).encode())
        client = Client(cfg_client, cafile=cert)
        lic, archive = root/'license.txt', root/'download.zip'
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            client.activate(invitation, lic)
            verify(lic.read_text().strip(), trust)
            client.download(invitation, lic, archive)
            if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
                raise ValueError('archive mismatch')
        finally:
            http.shutdown()
            thread.join()
    if not store.revoke(subscription):
        raise ValueError('revocation not recorded')
    seq, mac = store.audit_checkpoint()
    write_new(checkpoint_dir/'after-revoke', f'aevrix.audit.checkpoint.v1 {seq} {mac}\n'.encode())
    return dict(status='ok', mode='sandbox', transport='stripe_https_get' if transport_factory is StripeTestGET else 'fixture',
                ingress='tls_loopback_only', gateway_reads=counts[0], audit_records=seq,
                checks=['paid_current_renewal','signed_license','pinned_download','local_revocation'],
                archive_sha256=ARCHIVE_SHA256, hosted=False, stripe_writes=0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--state-parent', required=True, type=Path)
    p.add_argument('--stripe-version', default='2026-09-30.preview')
    a=p.parse_args()
    if not sys.stdin.isatty():
        p.error('interactive terminal required; do not send credentials in chat')
    try:
        args=[input(prompt+': ').strip() for prompt in ('Sandbox customer','Sandbox subscription','Sandbox price','Sandbox product')]
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            key=getpass.getpass('Restricted Stripe Sandbox key (hidden): ')
        print(json.dumps(run(a.state_parent, *args, a.stripe_version, key)))
        return 0
    except (Exception, KeyboardInterrupt):
        print('Sandbox proof denied. Check the current paid renewal, restricted read permissions, and private Linux state directory.', file=sys.stderr)
        return 3

if __name__=='__main__':
    sys.exit(main())
