"""Bounded Render-private TLS smoke test, never stores or accepts Stripe traffic."""
import http.server, ipaddress, os, pathlib, ssl, subprocess, tempfile, time
HOST = 'aevrix-sandbox-private-0vrm'
PORT = 10041
MARK = b'AEVRIX-SYNTHETIC-TLS-ONLY-v1'

class Probe(http.server.BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()
    def log_message(self, *_):
        pass
    def do_GET(self):
        if self.path != '/synthetic-tls-health' or self.headers.get_all('Host') != [f'{HOST}:{PORT}']:
            self.send_response_only(404)
            self.end_headers()
            return
        self.send_response_only(200)
        self.send_header('Content-Length', str(len(MARK)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(MARK)
        self.server.verified = True

class LocalPrivate(http.server.HTTPServer):
    verified = False
    def get_request(self):
        s, a = super().get_request()
        try:
            s.settimeout(3)
            return self.ctx.wrap_socket(s, server_side=True), a
        except BaseException:
            s.close()
            raise

def run():
    if (os.environ.get('RENDER')!='true' or os.environ.get('RENDER_SERVICE_TYPE')!='pserv'
            or os.environ.get('RENDER_SERVICE_ID')!='srv-dc69lbh5efls73avjf50'):
        raise ValueError('not the private Sandbox service')
    import re
    addresses = subprocess.run(['hostname','-I'],check=True,capture_output=True,text=True,timeout=4).stdout.split()
    networks = [ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
    candidates = {p for p in addresses if re.fullmatch(r'\d+\.\d+\.\d+\.\d+',p)
                  and any(ipaddress.IPv4Address(p) in n for n in networks)}
    if len(candidates) != 1:
        raise ValueError('one private instance IPv4 needed')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='aevrix-tls-proof-') as t:
        crt, key = (pathlib.Path(t)/n for n in ('ca.crt','site.key'))
        subprocess.run(['openssl','req','-x509','-nodes','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256',
                        '-days','1','-subj',f'/CN={HOST}','-addext',f'subjectAltName=DNS:{HOST}',
                        '-keyout',str(key),'-out',str(crt)],check=True,capture_output=True,timeout=5)
        with LocalPrivate((candidates.pop(),PORT),Probe) as server:
            server.timeout=0.5
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version=ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(crt,key)
            server.ctx=ctx
            import base64
            pem=crt.read_bytes()
            print('TLS_PROBE_CA '+base64.b64encode(pem).decode(),flush=True)
            end=time.monotonic()+360
            while time.monotonic()<end and not server.verified:
                server.handle_request()
            print('TLS_PROBE_RESULT '+('verified' if server.verified else 'expired'),flush=True)
if __name__=='__main__':
    run()
