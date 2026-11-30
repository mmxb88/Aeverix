"""One-event Stripe Sandbox HTTPS delivery rehearsal, not a production inbox."""
import json
import os
import re
import sys
import tempfile
from http.server import HTTPServer
from pathlib import Path

from edge import Handler, ROUTE
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "commercial/0.0.39"))
from server.webhooks import Inbox, MAX_BODY, Rejected, authenticate

EVENT = "invoice.paid"


def make_handler(inbox, target, secret):
    class ReceiptHandler(Handler):
        def do_POST(self):
            if self.path != ROUTE:
                return self.reply(404)
            if inbox is None:
                return self.reply(503)
            headers = self.headers
            if any(headers.get_all(x) for x in ("Transfer-Encoding", "Content-Encoding", "Expect")):
                return self.reply(400)
            length = headers.get_all("Content-Length") or []
            signature = headers.get_all("Stripe-Signature") or []
            media = headers.get_all("Content-Type") or []
            if len(length) != 1 or not re.fullmatch(r"[1-9][0-9]{0,8}", length[0]):
                return self.reply(400)
            if len(signature) != 1 or not 1 <= len(signature[0]) <= 2048:
                return self.reply(400)
            if len(media) != 1 or not re.fullmatch(r"application/json(?:;\s*charset=utf-8)?", media[0], re.I):
                return self.reply(415)
            size = int(length[0])
            if size > MAX_BODY:
                return self.reply(413)
            try:
                import time
                raw = self.rfile.read(size)
                if len(raw) != size:
                    return self.reply(400)
                receipt = authenticate(raw, signature[0], secret, int(time.time()))
                if receipt is None or receipt[:2] != (target, EVENT):
                    return self.reply(403)
                result = inbox.receive(raw, signature[0], secret)
                if result not in ("queued", "duplicate"):
                    return self.reply(503)
            except (Rejected, TimeoutError):
                return self.reply(400)
            except Exception:
                return self.reply(503)
            print(json.dumps({"proof":"aevrix_sandbox_signed_delivery","event_type":EVENT,
                              "verified_test_signature":True,"receipt":result,
                              "test_only_ephemeral":True,"stripe_writes":0}), flush=True)
            return self.reply(204)

        def do_GET(self):
            if self.path != "/healthz":
                return self.reply(404)
            return self.reply(200, json.dumps({"status":"ok","scope":"sandbox-signed-rehearsal",
                "armed_for_one_test_event":inbox is not None,"production":False}).encode())

        do_HEAD = do_GET
    return ReceiptHandler


if __name__ == "__main__":
    s = os.getenv("AEVRIX_SANDBOX_DESTINATION_SECRET", "")
    event = os.getenv("AEVRIX_SANDBOX_REHEARSAL_EVENT_ID", "")
    active = bool(re.fullmatch(r"whsec_[A-Za-z0-9_]{16,200}",s) and re.fullmatch(r"evt_[A-Za-z0-9]{1,120}",event))
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="aevrix-signed-test-") as tmp:
        inbox = Inbox.create(Path(tmp) / "only-test-event.sqlite") if active else None
        with HTTPServer(("0.0.0.0", int(os.environ["PORT"])), make_handler(inbox, event, s)) as server:
            server.serve_forever()
