"""Explicit loopback TLS test server, not a public HTTP gateway."""
import ssl
from .beta import make_server


def make_tls_server(beta, certfile, keyfile, port=0):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile,keyfile)
    server=make_server(beta,port)
    # Handshake happens after accept, with a socket timeout.
    original=server.get_request
    def get_request():
        sock,addr=original()
        try:
            sock.settimeout(3)
            return context.wrap_socket(sock,server_side=True),addr
        except BaseException:
            sock.close();raise
    server.get_request=get_request
    return server
