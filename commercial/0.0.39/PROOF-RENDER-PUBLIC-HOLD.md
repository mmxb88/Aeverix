# Public Render cutover: verified closed state

Run `python -B verify_render_hold.py` from this directory on an external host. Requires curl; no credentials, redirects, signed events or Stripe API calls. The unsigned webhook POST is the only POST. This is a baseline/rollback check, not a production acceptance test.

At 2026-11-30T17:12:05.141351+00:00, from outside Render, all seven HTTPS checks matched. The Render origin marker and security headers were present. Health was HTTP 200, with the exact closed message. Checkout, both webhooks, licence and download returned empty HTTP 503. The unsigned Live webhook POST also returned empty 503. The exact active edge deploy `dep-dc6hu297lnhs73f7ot7g` (`5a1e482f4d9fb9d5f2314f5202272f37f13f4b35`) intentionally stops before calling any receiver. Private Sandbox remained on `dep-dc6jbke1egvs73faruu0` (`3438ae43e81284bab6b89567c0143a93cba1be07`). No changes to either service.

The hosted synthetic rehearsal in [PROOF-RENDER-RELAY-RESTART-DELIVERY.md](PROOF-RENDER-RELAY-RESTART-DELIVERY.md) proves the candidate's edge-to-private link, but not its public Render HTTP adapter. In the next closed rehearsal, connect the actual public HTTPS listener to a private synthetic receiver. Keep Checkout disabled; require invalid or missing signature to fail without stored receipt, valid fixture to store once, replay to stay at one, and receiver failure to avoid acknowledging receipt. Preserve HTTPS origin/framing checks and verify externally, including that Checkout is still closed. An HTTP 200 health check is not a release signal.

Do not link Live secrets to the current Sandbox service. Render's [deployment documentation](https://render.com/docs/deploys#zero-downtime-deploys) excludes persistent-disk services from zero-downtime rolls. If using the same disk-backed private service for Live later, explicitly coordinate a maintenance window; keep versioned secret groups and a Sandbox rollback reference and confirm the old disk path stays intact. Additional paid services require separate authorization.

## Raw sanitized result

```json
{
  "status": "ok",
  "observed_at_utc": "2026-11-30T17:12:05.141351+00:00",
  "checkout_closed": true,
  "stripe_api_calls": 0,
  "signed_events_sent": 0,
  "checks": [
    {
      "method": "GET",
      "path": "/healthz",
      "http_status": 200,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "ee88111b621fc5c62af7ea85321ab4392750ee6469e3fddd9f806444d80511c5"
    },
    {
      "method": "GET",
      "path": "/v1/live/checkout",
      "http_status": 503,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    {
      "method": "GET",
      "path": "/v1/stripe/live/webhook",
      "http_status": 503,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    {
      "method": "GET",
      "path": "/v1/stripe/sandbox/webhook",
      "http_status": 503,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    {
      "method": "GET",
      "path": "/v1/live/license",
      "http_status": 503,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    {
      "method": "GET",
      "path": "/v1/live/download",
      "http_status": 503,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    {
      "method": "POST",
      "path": "/v1/stripe/live/webhook",
      "http_status": 503,
      "tls_peer_verified": true,
      "http_version": "2",
      "render_origin": true,
      "body_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    }
  ]
}
```
