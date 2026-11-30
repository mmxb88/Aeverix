# AEVRIX Sandbox HTTPS ingress preflight

This is a **free, separate Oregon Render test service** with auto-deploy off, no persistent disk, no secret, and no configured Stripe destination. It is not a signed event handler, production checkout, or licence gateway. It intentionally does not read any POST body or create state. No charge or Stripe write.

## Verified

- Source commit `9806e9fcab2398f33dd889e40b380a98406ad67d`, exact ingress SHA-256 `104b52488f2ea7db9c9c3f5721e2b2342cfd2c398501506554cdb5c03822f7dc`. Six local process/HTTP checks passed.
- Render deploy `dep-dc6deb56e07s73dk4mg0` was confirmed live 2026-11-30 at 01:54:28 UTC; its build verified the exact source hash.
- Public verified TLS: [health](https://aevrix-webhook-sandbox-preflight.onrender.com/healthz) reported Sandbox scope, `stripe_registered:false` and `accepts_events:false`. A harmless unsigned empty POST to the planned webhook path returned HTTP 503 and no body. No payment, provider event, licence, or customer data traversed the endpoint.
- The existing private Render sandbox service and its validated renewal state were not modified.

Next: pair a dedicated Sandbox signing secret with a narrowly scoped candidate, establish storage before accepting any commercial event, and verify delivery of the known test renewal event. No Live destination may point to this service. This does not validate provider delivery or authorize opening sales.
