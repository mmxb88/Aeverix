"""Temporary no-secret Render Sandbox ingress preflight. Never acknowledges events."""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

HEALTH = b'{"status":"ok","scope":"sandbox-ingress-preflight","stripe_registered":false,"accepts_events":false}\n'
ROUTE = "/v1/stripe/webhook"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "SandboxIngress"
    sys_version = ""

    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def log_message(self, *_):
        pass

    def reply(self, status, body=b""):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        if status == 503:
            self.send_header("Retry-After", "60")
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)
        self.close_connection = True

    def do_GET(self):
        self.reply(200, HEALTH) if self.path == "/healthz" else self.reply(404)

    do_HEAD = do_GET

    def do_POST(self):
        # Deliberately never read, store, or ingest a body at this stage.
        self.reply(503 if self.path == ROUTE else 404)


if __name__ == "__main__":
    port = int(os.environ["PORT"])
    if not 1 <= port <= 65535:
        raise ValueError("invalid PORT")
    with HTTPServer(("0.0.0.0", port), Handler) as server:
        server.serve_forever()
