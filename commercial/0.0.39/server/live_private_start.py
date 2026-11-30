"""Closed Live webhook-only listener for one isolated private Render service."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import ipaddress
import os
from pathlib import Path
import socketserver
import threading

from .live_render_runtime import STATE, SERVICE, compose
from .live_webhook_http import PATH, LiveWebhookEndpoint
from .live_webhook_relay import PRIVATE_PORT, _grant, wrap_private
from .sandbox_listener import PRIVATE, _Handler, pinned_server_context

CERTIFICATE = Path('/etc/secrets/aevrix-live-relay.pem')
CERT_KEY = Path('/etc/secrets/aevrix-live-relay.key')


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


def make_server(env, *, source, state=STATE):
    if (env.get('RENDER')!='true' or env.get('RENDER_SERVICE_TYPE')!='pserv'
            or env.get('RENDER_SERVICE_ID')!=SERVICE):
        raise ValueError('exact production private service required')
    ip=ipaddress.IPv4Address(env.get('AEVRIX_PRIVATE_BIND_IPV4',''))
    if not any(ip in net for net in PRIVATE):
        raise ValueError('explicit private network bind required')
    grant=_grant(env.get('AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT'))
    # compose requires initialized state and strictly separated Live configuration.
    app=compose(env,source=source,state=state)
    # Only the webhook is mounted, not checkout, login, or downloads.
    return PrivateLiveListener((str(ip),PRIVATE_PORT),receiver=app.webhook,grant=grant,
        tls_identity=(CERTIFICATE,CERT_KEY,env.get('AEVRIX_PRIVATE_TLS_DER_SHA256')))


def main():
    try:
        with make_server(os.environ,source=Path(__file__).resolve().parents[1]) as server:
            print('Live private webhook listener ready; Checkout closed.',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, TypeError, RuntimeError):
        print('Live private webhook startup refused; Checkout remains closed.')
        return 3


if __name__=='__main__':
    raise SystemExit(main())
