# AEVRIX Sandbox HTTPS ingress preflight

This is a **free, separate Oregon Render test service** with auto-deploy off, no persistent disk, no secret, and no configured Stripe destination. It is not a signed event handler, production checkout, or licence gateway. It intentionally does not read any POST body or create state. No charge or Stripe write.

## Verified

- Source commit `9806e9fcab2398f33dd889e40b380a98406ad67d`, exact ingress SHA-256 `104b52488f2ea7db9c9c3f5721e2b2342cfd2c398501506554cdb5c03822f7dc`. Six local process/HTTP checks passed.
- Render deploy `dep-dc6deb56e07s73dk4mg0` was confirmed live 2026-11-30 at 01:54:28 UTC; its build verified the exact source hash.
- Public verified TLS: [health](https://aevrix-webhook-sandbox-preflight.onrender.com/healthz) reported Sandbox scope, `stripe_registered:false` and `accepts_events:false`. A harmless unsigned empty POST to the planned webhook path returned HTTP 503 and no body. No payment, provider event, licence, or customer data traversed the endpoint.
- The existing private Render sandbox service and its validated renewal state were not modified.

Next: pair a dedicated Sandbox signing secret with a narrowly scoped candidate, establish storage before accepting any commercial event, and verify delivery of the known test renewal event. No Live destination may point to this service. This does not validate provider delivery or authorize opening sales.

## Real signed Stripe Sandbox delivery passed

On 2026-11-30 UTC, Stripe Workbench manually resent the same existing `invoice.paid` event twice from the dedicated test account to the dedicated free Oregon HTTPS receiver. Stripe showed **HTTP 204** for both attempts. The independent Render application log recorded a verified test signature, `queued` at 02:11:58 UTC and `duplicate` at 02:12:18 UTC on the **same running instance**. The receiver was pinned to one exact test event and retained no raw event or secrets in its logs. Runtime commit `1370256d050e3e05c2197489e9b93b6d4c1b1f9a`, armed test deployment `dep-dc6dgh6c6qcc73bt9mag`. No new payment, no Live calls, and no change to the existing private renewal sandbox. After proving delivery, disabled the isolated Stripe test destination and removed its temporary test settings from the free Render service. Cleanup deployment `dep-dc6dn78u01pc73c26h3g` finished live, and the HTTPS health response confirmed disarmed and not production.

This proves genuine Stripe signature verification over public HTTPS and same-process deduplication of one Sandbox event. It does not prove a persistent inbox across restart, automated buyer identity or customer fulfilment. The free rehearsal never processed a payment or issued a licence.
