"""No-secret, read-only Render Sandbox private reachability rehearsal."""
import http.client
import json
import os
from http.server import HTTPServer
from edge import Handler, ROUTE

HOST = "aevrix-sandbox-private-0vrm"
PORT = 10000

def reachable(connection=http.client.HTTPConnection):
    conn = connection(HOST, PORT, timeout=3)
    try:
        conn.request("GET", "/healthz", headers={"Connection": "close"})
        response = conn.getresponse()
        return response.status == 204 and response.read(1) == b""
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()

def serve():
    proof = dict(status="ok", scope="sandbox-network-preflight", private_health_204=reachable(),
                 webhook_armed=False, stripe_calls=0)
    print("AEVRIX_SANDBOX_NETWORK " + json.dumps(proof), flush=True)
    body = json.dumps(proof, separators=(",", ":")).encode()

    class ReadOnlyHealth(Handler):
        def do_GET(self):
            self.reply(200, body) if self.path == "/healthz" else self.reply(404)

        do_HEAD = do_GET

        def do_POST(self):
            self.reply(503 if self.path == ROUTE else 404)

    with HTTPServer(("0.0.0.0", int(os.environ["PORT"])), ReadOnlyHealth) as server:
        server.serve_forever()

if __name__ == "__main__":
    serve()
