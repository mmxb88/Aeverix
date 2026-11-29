# Hosted audited sandbox — startup preflight

Private sandbox only. No automatic migration, listener, payment or service creation. Use the existing local admin tools to provision a private schema-v2 invitation registry, dedicated random 32-byte HMAC key and distinct raw 32-byte Ed25519 signing key. Stop legacy writers during migration. Export the latest trusted checkpoint to independently controlled storage. Use owner-only directories and files on POSIX, equivalent private ACLs on Windows. The checkpoint must be in a separate directory; this check does NOT establish independent control, freshness or different physical storage. Never generate a replacement checkpoint from a suspected rolled-back database.

Example private configuration JSON (replace all example values; absolute paths; do not commit configuration or credentials):

```json
{
  "db": "/private/state/registry.db",
  "signing_key": "/private/state/signing.key",
  "audit_key": "/private/state/audit.key",
  "checkpoint": "/independent/checkpoints/latest",
  "archive": "/private/release/professional-original.zip",
  "price": "price_EXAMPLE",
  "product": "prod_EXAMPLE",
  "stripe_version": "2026-09-30.preview",
  "origin": "https://sandbox.example.invalid"
}
```

Supply the restricted Stripe **test** key as AEVRIX_STRIPE_TEST_KEY using the host's secret management. Set AEVRIX_HOSTED_CONFIG to the private config path. From commercial/0.0.39, run:

```sh
python -m server.hosted --config /private/config.json
```

Exit 0 means local startup checks passed, not Stripe connectivity or readiness of external TLS. Exit 3 means denied/unavailable. The WSGI factory is `server.hosted:create_app()`; call once in a single-process WSGI host. No server dependency, proxy or service is provisioned here. The independently trusted ingress must provide verified HTTPS scheme, correct Host, reject ambiguous request targets and duplicate/framing headers, redact credentials, and prevent bypass of ingress. Do not blindly trust client-forwarded headers. Multiple WSGI processes would bypass the in-process admission budget; do not use them with this candidate.

Startup checks require valid configuration, restricted test credential, distinct key material, authenticated audit journal and supplied checkpoint, pinned archive and explicit HTTPS origin. Startup is denied at 8,000 audit rows. This is a startup threshold, NOT a dynamic monitor: the running gateway continues to enforce its ordinary limit of 9,000, reserving 1,000 rows for revocation. Check capacity externally, stop ingress and perform maintenance before the threshold. Checkpoint is loaded once at startup; coordinate checkpoint refresh and restart with a trusted operator. Health endpoint only indicates liveness, not Stripe/storage readiness.

Before any deployment: rehearse independent checkpoint freshness/rollback and storage-full recovery; establish operational retention and durable private storage; verify trusted ingress and restricted single-process operation; complete hosted sandbox initial/renewal/refund/revocation acceptance; do not enable live billing. Current runtime denies live mode. See recovery/commercial-0.0.39-release-gates.md.
