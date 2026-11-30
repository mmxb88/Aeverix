"""One-shot HTTPS loopback smoke test. No external listeners or provider access."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import http.client
from ipaddress import ip_address
from pathlib import Path
import ssl
import tempfile
from wsgiref.simple_server import WSGIRequestHandler, make_server
from concurrent.futures import ThreadPoolExecutor

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import NameOID

from aevrix_render_disarmed import application, RESULT


class Quiet(WSGIRequestHandler):
    def log_message(self, *_):
        return


def smoke():
    host = '127.0.0.1'
    key = Ed25519PrivateKey.generate()
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'AEVRIX Startup Smoke')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(minutes=3))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address(host))]), critical=False)
            .sign(key, algorithm=None))
    with tempfile.TemporaryDirectory(prefix='aevrix-disarmed-tls-') as d:
        root=Path(d)
        pem, certfile = root/'key.pem',root/'ca.pem'
        pem.touch(mode=0o600,exist_ok=False)
        pem.write_bytes(key.private_bytes(serialization.Encoding.PEM,
              serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        certfile.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        https=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        https.minimum_version=ssl.TLSVersion.TLSv1_2
        https.load_cert_chain(certfile, pem)
        trusted=ssl.create_default_context(cafile=str(certfile))
        trusted.minimum_version=ssl.TLSVersion.TLSv1_2
        with make_server(host,0,application,handler_class=Quiet) as server:
            server.socket=https.wrap_socket(server.socket,server_side=True)
            with ThreadPoolExecutor(max_workers=1) as worker:
                future=worker.submit(server.serve_forever, .05)
                try:
                    def request(ctx,method,path):
                        conn=http.client.HTTPSConnection(host,server.server_port,context=ctx,timeout=3)
                        try:
                            conn.connect()
                            if ctx is trusted:
                                assert sha256(conn.sock.getpeercert(binary_form=True)).digest()==cert.fingerprint(hashes.SHA256())
                            conn.request(method,path)
                            with conn.getresponse() as reply:
                                return reply.status,reply.getheader('Cache-Control'),reply.read(4096)
                        finally:
                            conn.close()
                    assert request(trusted,'GET','/healthz')==(200,'no-store',RESULT)
                    for method,path in [('POST','/v1/live/checkout'),('POST','/v1/stripe/live/webhook'),
                                         ('POST','/v1/live/license'),('GET','/v1/live/download')]:
                        assert request(trusted,method,path)==(404,'no-store',b'')
                    try:
                        request(ssl.create_default_context(),'GET','/healthz')
                    except ssl.SSLCertVerificationError:
                        pass
                    else:
                        raise RuntimeError('untrusted certificate passed')
                finally:
                    server.shutdown()
                future.result(timeout=3)
    return 6


if __name__ == '__main__':
    print('AE_TLS_SMOKE_OK',smoke(),'loopback_only=True','stripe_calls=0')
