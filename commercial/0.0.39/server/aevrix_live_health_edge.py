"""Health-only Render edge for a temporary, disarmed production rehearsal."""
import base64
import hashlib
import http.client
import os
import re
import ssl
import time

from . import sandbox_render_edge as existing

ROUTE = "/v1/preflight/live-health"
UPSTREAM = "/v1/private/live-health"
PORT = 10043
PROOF = b'{"backend":"private","checkout_enabled":false,"webhook_enabled":false}'


def cert_context(certificate):
    ca = base64.b64decode(certificate, validate=True)
    if len(ca) > 4096 or ca.count(b"-----BEGIN CERTIFICATE-----") != 1:
        raise ValueError("one private health CA required")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_verify_locations(cadata=ca.decode("ascii"))
    return context


def health_probe(context, deadline, *, clock=time.time, dial=http.client.HTTPSConnection):
    if clock() >= deadline:
        return False
    connection = dial(existing.PRIVATE, PORT, context=context, timeout=3)
    try:
        connection.request("GET", UPSTREAM, headers={"Connection":"close"})
        with connection.getresponse() as reply:
            return (clock() < deadline and reply.status == 200
                    and reply.headers.get_all("Cache-Control") == ["no-store"]
                    and reply.read(len(PROOF)+1) == PROOF)
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def handler(existing_app, probe):
    previous = existing.handler(existing_app)
    class HealthEdge(previous):
        def do_GET(self):
            if self.path != ROUTE:
                return super().do_GET()
            if (self.raw_requestline not in (f"GET {ROUTE} HTTP/1.0\r\n".encode(),
                                             f"GET {ROUTE} HTTP/1.1\r\n".encode())
                    or self.valid_metadata()
                    or self.headers.get("Content-Length", "") not in ("", "0")):
                return self.reply(400)
            ok = probe()
            return self.reply(200, PROOF) if ok else self.reply(503)
    return HealthEdge


def main():
    with existing.configured(os.environ) as active:
        # This rehearsal deliberately refuses an armed Stripe Sandbox edge.
        if active is not None:
            raise ValueError("close Sandbox webhook first")
        raw = os.environ.pop("AEVRIX_PREFLIGHT_UNTIL", "")
        if not re.fullmatch(r"[0-9]{10}", raw):
            raise ValueError("absolute health deadline required")
        end=int(raw)
        # Expired deploys still retain the original disarmed Sandbox routes.
        if end-time.time()>1200:
            raise ValueError("rehearsal window exceeds twenty minutes")
        cert = os.environ.pop("AEVRIX_PREFLIGHT_CA")
        pin = os.environ.pop("AEVRIX_PREFLIGHT_CA_SHA256")
        if hashlib.sha256(base64.b64decode(cert,validate=True)).hexdigest()!=pin:
            raise ValueError("incorrect health CA pin")
        context=cert_context(cert)
        with existing.QuietServer(("0.0.0.0",int(os.environ["PORT"])),
                                  handler(active,lambda:health_probe(context,end))) as server:
            server.serve_forever()


if __name__=="__main__":
    main()
