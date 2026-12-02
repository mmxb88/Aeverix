"""Closed Live webhook-only listener for one isolated private Render service."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import fcntl
from hashlib import sha256
import ipaddress
import os
import re
import stat
import struct
from pathlib import Path
import socket
import socketserver
import sqlite3
from tempfile import TemporaryDirectory
import threading

from .audit_ops import write_new

from .live_google_identity import private_identity_listener
from .live_render_runtime import STATE, SERVICE, compose
from .live_webhook_http import PATH, LiveWebhookEndpoint
from .live_webhook_relay import PRIVATE_HOST, PRIVATE_PORT, _grant, wrap_private
from .sandbox_listener import PRIVATE, _Handler, pinned_server_context

CERTIFICATE = Path('/etc/secrets/aevrix-live-relay.pem')
CERT_KEY = Path('/etc/secrets/aevrix-live-relay.key')
DISCOVERY = PRIVATE_HOST + '-discovery'


class PrivateLiveListener(socketserver.TCPServer):
    allow_reuse_address=True
    request_queue_size=8

    def __init__(self, address, *, receiver, grant, tls_identity):
        ip=ipaddress.IPv4Address(address[0])
        if ((str(ip) != '127.0.0.1' and not any(ip in net for net in PRIVATE))
                or type(receiver) is not LiveWebhookEndpoint):
            raise ValueError('private Live TLS listener required')
        self._app=wrap_private(receiver,grant)
        self._route,self._host,self._timeout=PATH,receiver.host,5
        self._tls=pinned_server_context(*tls_identity)
        self._edge_digest=None
        self._live_relay_digest=sha256(_grant(grant).encode('ascii')).hexdigest()
        self._pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='live-webhook')
        self._slots=threading.BoundedSemaphore(2)
        try:
            super().__init__(address,_Handler)
        except BaseException:
            self._pool.shutdown(wait=False,cancel_futures=True)
            raise

    def server_close(self):
        super().server_close()
        self._pool.shutdown(wait=True,cancel_futures=True)

    def handle_error(self, _request, _client_address):
        pass


def private_address(env):
    if env.get('RENDER_DISCOVERY_SERVICE') != DISCOVERY:
        raise ValueError('exact Render discovery name required')
    rows = socket.getaddrinfo(DISCOVERY, None, socket.AF_INET, socket.SOCK_STREAM)
    if not rows or len(rows) > 16 or any(row[0] != socket.AF_INET for row in rows):
        raise ValueError('unambiguous IPv4 discovery required')
    addresses = {ipaddress.IPv4Address(row[4][0]) for row in rows}
    if len(addresses) != 1:
        raise ValueError('exactly one private instance address required')
    ip = next(iter(addresses))
    if not any(ip in net for net in PRIVATE):
        raise ValueError('private instance address required')
    return str(ip)


def local_render_address(env):
    """Use the verified Render instance interface, not readiness-gated service DNS."""
    if env.get('RENDER_DISCOVERY_SERVICE') != DISCOVERY:
        raise ValueError('exact Render discovery name required')
    if 'eth0' not in {name for _, name in socket.if_nameindex()}:
        raise ValueError('expected private Render interface required')
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        raw=fcntl.ioctl(sock.fileno(),0x8915,struct.pack('256s',b'eth0'))
    ip=ipaddress.IPv4Address(socket.inet_ntoa(raw[20:24]))
    if not any(ip in net for net in PRIVATE):
        raise ValueError('private instance address required')
    return str(ip)


def _read_render_mount(path):
    """Read a pinned file from Render's root-owned, read-only secret mount."""
    root=Path('/etc/secrets')
    real=path.resolve(strict=True)
    if (not path.is_symlink() or real.parent.parent!=root or real.name!=path.name
            or not re.fullmatch(r'\.\.\d{4}_\d{2}_\d{2}_\d{2}_\d{2}_\d{2}\.\d+',real.parent.name)
            or not (os.statvfs(real.parent).f_flag & os.ST_RDONLY)):
        raise ValueError('unexpected Render secret mount')
    with os.fdopen(os.open(real,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as stream:
        info=os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=0
                or stat.S_IMODE(info.st_mode)!=0o640):
            raise ValueError('unexpected Render secret file permissions')
        data=stream.read(65537)
        if not 0<len(data)<=65536:
            raise ValueError('invalid Render secret file length')
    return real.parent,data


@contextmanager
def render_tls_files():
    """Stage both TLS files for the existing owner-only loader; never store them on disk volume."""
    generation,certificate=_read_render_mount(CERTIFICATE)
    key_generation,key=_read_render_mount(CERT_KEY)
    if generation!=key_generation:
        raise ValueError('Render secret mount changed during startup')
    with TemporaryDirectory(prefix='aevrix-live-tls-',dir='/tmp') as temp:
        cert_path,key_path=Path(temp)/'relay.pem',Path(temp)/'relay.key'
        write_new(cert_path,certificate)
        write_new(key_path,key)
        yield cert_path,key_path


def make_server(env, *, source, state=STATE, report=lambda _stage: None):
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=SERVICE
            or env.get('RENDER_DISCOVERY_SERVICE')!=DISCOVERY
            or 'AEVRIX_PRIVATE_BIND_IPV4' in env):
        raise ValueError('exact production private service and dynamic discovery required')
    report('identity-ok')
    grant=_grant(env.get('AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT'))
    report('relay-grant-ok')
    # Incomplete configuration must refuse before DNS resolution or bind.
    app=compose(env,source=source,state=state)
    report('production-state-ok')
    ip=local_render_address(env) if state == STATE else private_address(env)
    report('private-address-ok')
    # The kernel must allow binding this local address. No wildcard fallback.
    fingerprint=env.get('AEVRIX_PRIVATE_TLS_DER_SHA256')
    if state == STATE:
        with render_tls_files() as (certificate, key):
            report('mount-staged')
            pinned_server_context(certificate,key,fingerprint)
            report('certificate-pin-ok')
            listener=PrivateLiveListener((ip,PRIVATE_PORT),receiver=app.webhook,grant=grant,
                tls_identity=(certificate,key,fingerprint))
            listener._pilot_app=app if app.checkout is not None or hasattr(app,'managed_identity') else None
            return listener
    listener=PrivateLiveListener((ip,PRIVATE_PORT),receiver=app.webhook,grant=grant,
        tls_identity=(CERTIFICATE,CERT_KEY,fingerprint))
    listener._pilot_app=app if app.checkout is not None or hasattr(app,'managed_identity') else None
    return listener


def main():
    try:
        with make_server(os.environ,source=Path(__file__).resolve().parents[1],
                report=lambda stage: print('Live private preflight: '+stage,flush=True)) as server:
            print('Live private webhook listener ready; Checkout closed.',flush=True)
            try:
                identity=private_identity_listener(os.environ,server.server_address[0],server._tls,
                                                   pilot_app=server._pilot_app)
            except (OSError,ValueError,TypeError,RuntimeError,sqlite3.Error,KeyError) as exc:
                print('Live Google identity listener refused; Stripe receiver remains active. '
                      +type(exc).__name__,flush=True)
                return server.serve_forever()
            with identity:
                worker=threading.Thread(target=identity.serve_forever,name='google-identity',daemon=True)
                worker.start()
                print('Live Google identity listener ready; Checkout closed.',flush=True)
                try:
                    server.serve_forever()
                finally:
                    identity.shutdown()
                    worker.join(6)
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        print('Live private webhook startup refused; Checkout remains closed. '
              +type(exc).__name__+' errno='+str(getattr(exc,'errno',None)),flush=True)
        return 3


if __name__=='__main__':
    raise SystemExit(main())

