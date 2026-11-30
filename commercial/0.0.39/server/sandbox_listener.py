"""Minimal defensive listener for the two fixed Sandbox webhook apps only."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import hashlib
import hmac
from http import HTTPStatus
import io
import ipaddress
import re
import socket
import socketserver
import ssl
import threading
import time

from .audit_ops import read_private
from .sandbox_capture import ROUTE as CAPTURE
from .sandbox_receipt_handoff import ROUTE as INBOX
from .webhooks import MAX_BODY

HEADER_MAX=8192
STATUS={204,400,401,403,404,405,429,503}
PRIVATE=tuple(ipaddress.ip_network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
_TOKEN=rb"[A-Za-z0-9!#$%&'*+.^_\x60|~-]+"
_FORBIDDEN={b'transfer-encoding',b'trailer',b'te',b'upgrade',b'expect',b'content-encoding',
            b'proxy-authorization',b'proxy-connection',b'cookie',b'origin',b'range'}


class InvalidRequest(ValueError):
    def __init__(self,status=400):
        self.status=status


def pinned_server_context(certificate, key, fingerprint):
    pem=read_private(certificate,65536).decode('ascii')
    if (pem.count('-----BEGIN CERTIFICATE-----')!=1
            or not isinstance(fingerprint,str) or not re.fullmatch('[0-9a-f]{64}',fingerprint)
            or not hmac.compare_digest(hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(),fingerprint)):
        raise ValueError('private TLS certificate pin mismatch')
    read_private(key,65536) # Verify regular file and restrictive permissions.
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certificate,key)
    return ctx


def _remaining(deadline):
    delay=deadline-time.monotonic()
    if delay<=0:
        raise TimeoutError()
    return delay


def _recv(sock,n,deadline):
    sock.settimeout(_remaining(deadline))
    return sock.recv(n)


def _request(sock,deadline,route,host,edge_digest=None, *, live_relay_digest=None):
    data=bytearray()
    while (end:=data.find(b'\r\n\r\n'))<0:
        if len(data)>=HEADER_MAX:
            raise InvalidRequest()
        piece=_recv(sock,min(2048,HEADER_MAX-len(data)),deadline)
        if not piece:
            raise InvalidRequest()
        data.extend(piece)
    lines=bytes(data[:end]).split(b'\r\n')
    if len(lines)>41:
        raise InvalidRequest()
    start=lines.pop(0).split(b' ')
    if len(start)!=3 or start[2]!=b'HTTP/1.1':
        raise InvalidRequest()
    if start[1]!=route.encode('ascii'):
        raise InvalidRequest(404)
    if start[0]!=b'POST':
        raise InvalidRequest(405)
    hdr={}
    for item in lines:
        key,sep,val=item.partition(b':')
        key=key.lower()
        if (not sep or not re.fullmatch(_TOKEN,key) or key in hdr
                or key in _FORBIDDEN or not re.fullmatch(rb'[\x20-\x7e]*',val)):
            raise InvalidRequest()
        # No forwarded information enters WSGI; reject it at the raw boundary.
        if key==b'forwarded' or key.startswith(b'x-forwarded-'):
            raise InvalidRequest()
        hdr[key]=val.strip(b' ')
    proof=hdr.get(b'x-aevrix-edge-proof')
    if edge_digest is None:
        if proof is not None:
            raise InvalidRequest()
    elif (proof is None or not re.fullmatch(rb'[A-Za-z0-9_-]{43}',proof)
          or not hmac.compare_digest(hashlib.sha256(proof).hexdigest(),edge_digest)):
        raise InvalidRequest(403)
    live_relay=hdr.get(b'x-aevrix-live-relay')
    if live_relay_digest is None:
        if live_relay is not None:
            raise InvalidRequest()
    elif live_relay is None or not re.fullmatch(rb'[A-Za-z0-9_-]{43}',live_relay):
        raise InvalidRequest(403)
    if hdr.get(b'host')!=host.encode('ascii') or hdr.get(b'content-type')!=b'application/json':
        raise InvalidRequest()
    if hdr.get(b'connection',b'close').lower()!=b'close':
        raise InvalidRequest()
    if (route==INBOX)!=(b'authorization' in hdr):
        raise InvalidRequest()
    n=hdr.get(b'content-length',b'')
    if not re.fullmatch(rb'[1-9][0-9]{0,5}',n) or int(n)>MAX_BODY or not hdr.get(b'stripe-signature'):
        raise InvalidRequest()
    n=int(n)
    body=bytearray(data[end+4:])
    if len(body)>n:
        raise InvalidRequest()
    while len(body)<n:
        piece=_recv(sock,min(16384,n-len(body)),deadline)
        if not piece:
            raise InvalidRequest()
        body.extend(piece)
    if (live_relay_digest is not None
            and not hmac.compare_digest(hashlib.sha256(live_relay).hexdigest(),live_relay_digest)):
        raise InvalidRequest(403)
    env={'REQUEST_METHOD':'POST','SCRIPT_NAME':'','PATH_INFO':route,'QUERY_STRING':'',
         'SERVER_PROTOCOL':'HTTP/1.1','CONTENT_TYPE':'application/json','CONTENT_LENGTH':str(n),
         'HTTP_HOST':host,'HTTP_STRIPE_SIGNATURE':hdr[b'stripe-signature'].decode('ascii'),
         'wsgi.version':(1,0),'wsgi.url_scheme':'https','wsgi.input':io.BytesIO(body),
         'wsgi.errors':io.StringIO(),'wsgi.multithread':True,'wsgi.multiprocess':False,'wsgi.run_once':False}
    if route==INBOX:
        env['HTTP_AUTHORIZATION']=hdr[b'authorization'].decode('ascii')
    if live_relay_digest is not None:
        env['HTTP_X_AEVRIX_LIVE_RELAY']=live_relay.decode('ascii')
    return env


def _run_app(app,env):
    sent=[]
    def start(status,headers,exc_info=None):
        if sent or exc_info is not None or len(status)<4 or status[3]!=' ':
            raise ValueError()
        sent.append(int(status[:3]))
    result=app(env,start)
    try:
        for i,part in enumerate(result):
            if i>=8 or type(part) is not bytes or part:
                return 503
    finally:
        if hasattr(result,'close'):
            result.close()
    return sent[0] if len(sent)==1 and sent[0] in STATUS else 503


def _respond(sock,code,deadline):
    length = '' if code == 204 else 'Content-Length: 0\r\n'
    response=(f'HTTP/1.1 {code} {HTTPStatus(code).phrase}\r\n'
              f'Connection: close\r\n{length}Cache-Control: no-store\r\n'
              'X-Content-Type-Options: nosniff\r\n\r\n').encode('ascii')
    sock.settimeout(_remaining(deadline))
    sock.sendall(response)


class _Handler(socketserver.BaseRequestHandler):
    def handle(self):
        server=self.server
        deadline=time.monotonic()+server._timeout
        transport=self.request
        try:
            if server._tls is not None:
                transport.settimeout(_remaining(deadline))
                transport=server._tls.wrap_socket(transport,server_side=True,do_handshake_on_connect=False)
                transport.settimeout(_remaining(deadline))
                transport.do_handshake()
            elif self.client_address[0]!='127.0.0.1':
                return
            try:
                env=_request(transport,deadline,server._route,server._host,server._edge_digest,
                             live_relay_digest=server._live_relay_digest)
                if not server._slots.acquire(blocking=False):
                    code=503
                else:
                    try:
                        work=server._pool.submit(_run_app,server._app,env)
                    except Exception:
                        server._slots.release()
                        raise
                    work.add_done_callback(lambda _work:server._slots.release())
                    code=work.result(_remaining(deadline))
            except InvalidRequest as exc:
                code=exc.status
            except (TimeoutError,OSError):
                return
            except Exception:
                code=503
            _respond(transport,code,deadline)
        except (TimeoutError,OSError):
            return
        finally:
            if transport is not self.request:
                transport.close()


class SandboxListener(socketserver.TCPServer):
    """Direct TLS, or an explicitly authenticated local edge on 127.0.0.1.

    The local edge must prevent app-port bypass; this is not a drop-in for a
    managed edge that sends plain HTTP to a publicly reachable service port.
    """
    allow_reuse_address=True
    request_queue_size=8

    def __init__(self,address,*,app,route,host,tls_identity=None,trust_local_edge=False,edge_proof_sha256=None,deadline=5):
        ip=ipaddress.IPv4Address(address[0])
        if (route not in (CAPTURE,INBOX) or not callable(app) or not isinstance(host,str)
                or not re.fullmatch(r'[a-z0-9.-]{1,253}(?::[0-9]{1,5})?',host)
                or type(deadline) not in (int,float) or not 0.1<=deadline<=10):
            raise ValueError('fixed private Sandbox listener configuration required')
        tls=None
        if tls_identity is None:
            if (route!=CAPTURE or trust_local_edge is not True or str(ip)!='127.0.0.1'
                    or not isinstance(edge_proof_sha256,str)
                    or not re.fullmatch('[0-9a-f]{64}',edge_proof_sha256)):
                raise ValueError('verified local edge required')
        else:
            if (trust_local_edge is not False or edge_proof_sha256 is not None or type(tls_identity) is not tuple or len(tls_identity)!=3
                    or not (str(ip)=='127.0.0.1' or any(ip in net for net in PRIVATE))):
                raise ValueError('private direct TLS required')
            tls=pinned_server_context(*tls_identity)
        self._app,self._route,self._host,self._tls,self._timeout=app,route,host,tls,deadline
        self._edge_digest=edge_proof_sha256
        self._live_relay_digest=None
        self._pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix='sandbox-webhook')
        self._slots=threading.BoundedSemaphore(2)
        try:
            super().__init__(address,_Handler)
        except BaseException:
            self._pool.shutdown(wait=False,cancel_futures=True)
            raise

    def server_close(self):
        super().server_close()
        self._pool.shutdown(wait=False,cancel_futures=True)

    def handle_error(self,_request,_client_address):
        pass # Never emit request data, headers, or exception tracebacks.
