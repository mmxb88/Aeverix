"""Credential-free, non-payment check of the currently closed AEVRIX Render ingress."""
import hashlib
import json
import os
from datetime import datetime, timezone
import subprocess
import sys
import tempfile
from pathlib import Path

ORIGIN = "https://aevrix-webhook-sandbox-preflight.onrender.com"
CLOSED = ("/v1/live/checkout", "/v1/stripe/live/webhook", "/v1/stripe/sandbox/webhook",
          "/v1/live/license", "/v1/live/download")
HEALTH = b"aevrix paid edge: checkout closed\n"

def check(method, path, status, want):
    with tempfile.TemporaryDirectory(prefix="aevrix-ingress-") as tmp:
        headers, body = Path(tmp)/"headers",Path(tmp)/"body"
        args = ["curl", "--disable", "--silent", "--show-error", "--max-time", "9", "--proto", "=https",
                "--tlsv1.2", "--max-filesize", "4096", "--dump-header", str(headers),
                "--output", str(body), "--write-out", "%{response_code} %{ssl_verify_result} %{http_version}"]
        if method=="HEAD":
            args+=["--head"]
        elif method=="POST":
            if path!="/v1/stripe/live/webhook":
                raise ValueError("only an unsigned empty webhook POST is allowed")
            args+=["--request", "POST", "--header", "Content-Type: application/json", "--data-binary", ""]
        args+=["--url", ORIGIN+path]
        result = subprocess.run(args,check=True,capture_output=True,text=True,timeout=11).stdout
        actual,tls,http = result.split()
        if int(actual)!=status or tls!="0":
            raise RuntimeError(f"{method} {path}: status {actual}, TLS verification {tls}")
        raw=body.read_bytes()
        if (want is not None and raw!=want) or (method=="HEAD" and status!=200 and raw not in (b"",headers.read_bytes())):
            # curl writes headers to output on HEAD. No response body is required in this case.
            raise RuntimeError(f"{method} {path}: unexpected body")
        header_lines = headers.read_text().replace("\r","").split("\n")
        for line in ("cache-control: no-store","x-content-type-options: nosniff","referrer-policy: no-referrer"):
            if line not in [x.lower() for x in header_lines]:
                raise RuntimeError(f"{method} {path}: missing security header {line}")
        render_origin = any(x.lower().startswith("x-render-origin-server: aevrix") for x in header_lines)
        if not render_origin:
            raise RuntimeError(f"{method} {path}: origin marker missing")
        return {"method":method,"path":path,"http_status":int(actual),"tls_peer_verified":True,
                "http_version":http,"render_origin":render_origin,
                "body_sha256":hashlib.sha256(raw).hexdigest() if method!="HEAD" else None}

def main():
    batch=[check("GET","/healthz",200,HEALTH)]
    batch += [check("GET",path,503,b"") for path in CLOSED]
    batch += [check("POST","/v1/stripe/live/webhook",503,b"")]
    print(json.dumps({"status":"ok","observed_at_utc":datetime.now(timezone.utc).isoformat(),
                     "checkout_closed":True,"stripe_api_calls":0,"signed_events_sent":0,"checks":batch},indent=2))

if __name__=="__main__":
    main()
