"""Production gateway first boot: independent infrastructure, no payment routes."""
import os
import re
from http.server import BaseHTTPRequestHandler, HTTPServer


def serve(env):
    host = env.get("RENDER_EXTERNAL_HOSTNAME", "")
    if (env.get("RENDER") != "true" or env.get("RENDER_SERVICE_TYPE") != "web"
            or not re.fullmatch(r"srv-[a-z0-9]{12,30}", env.get("RENDER_SERVICE_ID", ""))
            or not re.fullmatch(r"aevrix-billing(?:-[a-z0-9]{4,16})?\.onrender\.com", host)
            or env.get("RENDER_EXTERNAL_URL") != "https://"+host
            or any(k.startswith(("STRIPE_", "GOOGLE_", "AEVRIX_")) for k in env)):
        raise ValueError("Wrong dedicated Render gateway or application secrets present")
    port = int(env.get("PORT", "10000"))

    class ClosedHandler(BaseHTTPRequestHandler):
        server_version = "AEVRIX"
        sys_version = ""
        def setup(self):
            self.request.settimeout(4)
            super().setup()
        def log_message(self, *_):
            pass
        def reject_or_health(self):
            body = b""
            if self.headers.get_all("Host") != [host]:
                status = 400
            elif self.command in ("GET", "HEAD") and self.path == "/healthz":
                status, body = 200, b"aevrix production gateway: checkout closed\n"
            else:
                status = 503
            self.send_response(status)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            if body and self.command != "HEAD":
                self.wfile.write(body)
        do_GET = do_HEAD = do_POST = reject_or_health

    with HTTPServer(("0.0.0.0", port), ClosedHandler) as listener:
        print("AEVRIX production gateway: checkout closed", flush=True)
        listener.serve_forever()


if __name__ == "__main__":
    serve(os.environ)
