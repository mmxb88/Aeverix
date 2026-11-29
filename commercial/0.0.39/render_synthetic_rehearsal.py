"""Synthetic Render acceptance. No real Stripe API or public gateway."""
import datetime, fcntl, hashlib, ipaddress, json, os, secrets, sqlite3, ssl, stat, time, uuid
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener
from wsgiref.simple_server import WSGIRequestHandler, make_server

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from server.audit import AuditError
from server.audit_ops import main as audit_main, open_registry, write_new
from server.hosted import build
from server.invitations import Invitations
from server.run import ARCHIVE_SHA256
from test_stripe_lookup import fixture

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

def require(condition, stage):
    if not condition:
        raise RuntimeError(stage)

def fixture_factory(key, version):
    require(key == "rk_test_synthetic", "fixture key required")
    def get(path, query, timeout):
        return fixture(int(time.time()))[path]
    return get

def app(cfg_path):
    return build(cfg_path, {"AEVRIX_STRIPE_TEST_KEY": "rk_test_synthetic"}, fixture_factory)

def write_json(path, value):
    write_new(path, json.dumps(value, separators=(",", ":")).encode())

def load_json(path):
    return json.loads(path.read_text())

def run_http(root, config, token, license=None):
    # A new certificate at every start; pin it to the local client for this start.
    run = root / ("tls-"+uuid.uuid4().hex)
    run.mkdir(mode=0o700)
    ca, key = run / "ca.pem", run / "tls.key"
    cert_for_loopback(ca, key)
    with listen(ca, key) as http:
        origin = f"https://127.0.0.1:{http.server_port}"
        config = dict(config, origin=origin)
        cfg = run / "config.json"
        write_json(cfg, config)
        http.set_app(app(cfg))
        opener = build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=str(ca))))
        def req(path, method, lic=None):
            headers = {"Authorization": "Bearer "+token}
            if lic:
                headers["X-AEVRIX-License"] = lic
            try:
                with opener.open(Request(origin+path, headers=headers, method=method), timeout=5) as res:
                    return res.status, res.read(16*1024*1024+1)
            except HTTPError as err:
                with err:
                    return err.code, err.read(1024)
        t = Thread(target=http.serve_forever, daemon=True)
        t.start()
        try:
            if license is not None:
                require(req("/v1/download", "GET", license) == (401, b""), "revoked download allowed")
            else:
                status, data = req("/v1/license", "POST")
                require(status == 200, "synthetic licence failed")
                license = json.loads(data)["license"]
                status, data = req("/v1/download", "GET", license)
                require(status == 200 and hashlib.sha256(data).hexdigest() == ARCHIVE_SHA256, "archive check failed")
            return license
        finally:
            http.shutdown()
            t.join(timeout=5)
            require(not t.is_alive(), "TLS worker did not exit")

def execute(root):
    db = root / "state" / "registry.db"
    old = root / "state" / "before-revoke.db"
    audit = root / "state" / "audit.key"
    key = root / "state" / "signing.key"
    before = root / "checkpoints" / "before"
    after = root / "checkpoints" / "after"
    marker = root / "first-boot.json"
    scratch = root / "proof-inputs.json"
    cfg = dict(db=str(db), audit_key=str(audit), signing_key=str(key), checkpoint=str(before),
               archive=str(Path(__file__).with_name("professional-original.zip").resolve()),
               price="price_test", product="prod_test", stripe_version="2026-09-30.preview",
               origin="https://127.0.0.1:10000")
    boot_id = uuid.uuid4().hex
    report = dict(data="synthetic", boot_id=boot_id, stripe_network_calls=0, public_ingress=False)
    if not marker.exists():
        # A partial run must fail closed, not overwrite or reseed its state.
        require(not any(p.name != "runner.lock" for p in root.iterdir()), "partial state: no auto reseed")
        db.parent.mkdir(mode=0o700)
        before.parent.mkdir(mode=0o700)
        Invitations.create(db)
        require(audit_main(["generate-key","--output",str(audit)]) == 0, "audit key setup")
        require(audit_main(["enable","--db",str(db),"--key",str(audit)]) == 0, "audit setup")
        store = open_registry(db, audit)
        token = store.issue("cus_test", "sub_test", 86400)
        write_new(key, secrets.token_bytes(32))
        require(audit_main(["checkpoint","--db",str(db),"--key",str(audit),"--output",str(before)]) == 0, "pre checkpoint")
        lic = run_http(root, cfg, token)
        with closing(sqlite3.connect(db)) as src, closing(sqlite3.connect(old)) as dst:
            src.backup(dst)
        old.chmod(0o600)
        require(store.revoke("sub_test"), "synthetic revocation failed")
        require(audit_main(["checkpoint","--db",str(db),"--key",str(audit),"--previous",str(before),"--output",str(after)]) == 0, "post checkpoint")
        write_json(scratch, dict(token=token, license=lic, archive_ok=True))
        write_json(marker, dict(boot_id=boot_id))
        report.update(phase="seeded", archive_sha256_verified=True, ready_for_service_restart=True)
    else:
        previous = load_json(marker)["boot_id"]
        material = load_json(scratch)
        require(previous != boot_id and material["archive_ok"] is True, "first boot receipt missing")
        cfg["checkpoint"] = str(after)
        run_http(root, cfg, material["token"], material["license"])
        stale = root / ("stale-"+boot_id+".json")
        write_json(stale, dict(cfg, db=str(old)))
        try:
            app(stale)
        except AuditError:
            pass
        else:
            raise RuntimeError("stale database was accepted")
        report.update(phase="restart_verified", first_boot_id=previous,
                      archive_sha256_verified=True, revoked_download_http=401, stale_database="refused",
                      independent_checkpoint=False)
    print("AEVRIX_RENDER_PROOF "+json.dumps(report), flush=True)

class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(204 if self.path == "/healthz" else 404)
        self.end_headers()
    def log_message(self, *args):
        pass

if __name__ == "__main__":
    os.umask(0o077)
    require(os.environ.get("AEVRIX_RENDER_SYNTHETIC") == "1" and not os.environ.get("AEVRIX_STRIPE_TEST_KEY"), "synthetic-only launch required")
    mount = Path("/var/data")
    require(mount.is_dir() and not mount.is_symlink() and any(
        len(fields := line.split()) > 5 and fields[4] == str(mount)
        for line in Path("/proc/self/mountinfo").read_text().splitlines()
    ), "persistent mount missing")
    root = mount / "aevrix-synthetic-v1"
    root.mkdir(mode=0o700, exist_ok=True)
    st = root.lstat()
    require(stat.S_ISDIR(st.st_mode) and st.st_uid == os.getuid() and not (st.st_mode & 0o077), "owner-only directory required")
    with (root / "runner.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        execute(root)
        # Render's internal port exposes liveness only, never licence routes.
        with HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), Health) as http:
            http.serve_forever()
