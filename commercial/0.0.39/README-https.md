# AEVRIX Commercial 0.0.32 — HTTPS client candidate

Private sandbox milestone; the original Professional archive, 0.0.31 operator-controlled Checkout fulfillment, and 0.0.29 MCP candidate remain unchanged. New `remote_client.py` provides opt-in HTTPS activation and download with an independently provisioned origin and Ed25519 trust. The original loopback `activate.py` is unchanged. This is not self-service signup, a production server or a Render deployment.

## Operator and client setup

After independently authenticating the customer and completing the 0.0.31 onboarding, the trusted operator must provision the invitation and a connection configuration through an authenticated confidential channel. Do not accept a trust key or endpoint supplied by a payment redirect. Use a private directory (0700) and regular files (0600); on Windows use equivalent restrictive ACLs. The invitation remains a reusable bearer credential until expiration, rotation or revocation. A public endpoint does not yet exist in this milestone. Configuration example (placeholders only):

```json
{
  "origin": "https://sandbox.example.invalid",
  "trust": {
    "public_key_hex": "REPLACE_WITH_INDEPENDENTLY_VERIFIED_64_HEX_CHARACTERS",
    "customer_id": "cus_REPLACE",
    "subscription_id": "sub_REPLACE",
    "price_id": "price_REPLACE",
    "live_mode": false
  }
}
```

```sh
python remote_client.py --config private/connection.json activate --license-file private/license.txt
python remote_client.py --config private/connection.json download --license-file private/license.txt --output private/professional.zip
```

The CLI reads the invitation from a hidden interactive prompt; no command-line token. Uses platform CA trust and hostname verification, TLS 1.2 minimum. An independently provisioned `--ca-file` can replace the default CA bundle for controlled testing; do not obtain it from an untrusted server. Strict origin syntax, exact routes, no redirects or environment proxies. Responses must have unambiguous Content-Length, exact MIME and no-store, no transfer encoding or compression. License is verified against the configured identity/key before atomic replacement. Download requires a currently valid local license, fresh server-side entitlement, and both a matching digest header and body SHA-256 against the pinned original archive. Old output is preserved on failures before replacement. Temporary files are private and fsynced, but parent-directory fsync and crash-durable rename are not promised. Private trusted filesystem/operator required; no hostile same-user process protection. Socket timeout is not a hard total deadline. No secret, real connection configuration or certificate is bundled.

## Local verification

`python -m unittest -v` exercises the original 80 tests and 11 new methods. `server.tls_local.make_tls_server` wraps the existing loopback-only beta server with a certificate and a minimum TLS version. It is a test harness; never expose it directly to the Internet. Test certificates are generated ephemerally, not distributed. The new tests cover genuine local TLS activation/download, refund and invitation revocation, unknown CA, wrong hostname, wrong independent signing key, redirect rejection, corrupted archive, duplicate length, invalid license before network request and private path guards. Stripe responses remain synthetic in these tests. The existing admin must still authenticate the customer's identity before issuing an invitation; there is no independent end-user account, password or MFA system.

## Render release gates

1. Confirm intended workspace and service, current source repository, branch, deploy settings and billing before changes. Deploy static marketing site separately from any license backend. Do not advertise an unavailable checkout or distribute the private archive publicly.
2. Production-grade HTTP server/gateway, explicit external origin/Host, bounded workers and request deadlines, rate limiting, strict forwarding trust, safe TLS termination and unambiguous response framing compatible with the client. The current test server binds loopback and is deliberately not a public deployment target. No public bind or Render Blueprint introduced.
3. Persistent private disk with a single writer for SQLite; private secrets outside source; controlled backups and recovery; independently provisioned signing key and customer trust; authenticated operator onboarding and secure delivery of invitations. Do not reuse stale database snapshots as revocation state.
4. Verify restricted sandbox runtime Stripe transport with a real completed Checkout and a denied refunded/invalid case, through the actual configured backend. No automatic provisioning based on a browser redirect. No live mode or tax changes.
5. Conduct public HTTPS acceptance and deployment review before promoting any commercial service. Existing offline license may remain valid for up to 24 hours; downloaded files cannot be recalled. No DRM claim.

Render connector reported no selected workspace. No service listing, deployment, service mutation, external HTTP verification or spend performed in this milestone. Separate public MCP release still requires explicit redistribution/license decision and publisher authentication.
