# AEVRIX Commercial 0.0.30 — private sandbox operations

This is a separate commercial-backend milestone, not a new MCP core package. The 0.0.29 guarded publication candidate and the public MIT 0.0.9 package remain unchanged. The Professional 0.1.3-pre client archive is reproduced byte-for-byte, not relicensed or distributed publicly. The server remains loopback-only and invitation-based.

## Reproduce locally

Use Python 3.10+ and the pinned dependency in `requirements.txt`; run `python -m unittest -v`. A trusted operator must create a private directory with mode 0700 (Windows: equivalent restrictive ACLs), generate an independent Ed25519 signing key as a raw 32-byte seed in a private regular file (0600), and provision a restricted **sandbox** Stripe key through a secure environment mechanism. Do not put credentials in source, CLI arguments, logs or this archive. A key-generation example using a trusted local Python environment:

```sh
umask 077
mkdir -m 700 ./private
python -c 'from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey; from cryptography.hazmat.primitives import serialization; from pathlib import Path; k=Ed25519PrivateKey.generate(); p=Path("private/signing.key"); f=p.open("xb"); f.write(k.private_bytes(serialization.Encoding.Raw,serialization.PrivateFormat.Raw,serialization.NoEncryption())); f.close()'
python -m server.admin --db private/invitations.db init
```

An authenticated administrator obtains the customer and subscription IDs from the Stripe sandbox, then creates a private invitation (maximum 30 days; default 24 hours). Example placeholders only:

```sh
python -m server.admin --db private/invitations.db invite --customer cus_REPLACE --subscription sub_REPLACE --output private/invitation.txt
python -m server.admin --db private/invitations.db rotate --subscription sub_REPLACE --output private/new-invitation.txt
python -m server.admin --db private/invitations.db revoke --subscription sub_REPLACE
```

Tokens are random 256-bit values; only their SHA-256 digests are stored. The database is single-host SQLite with bounded capacity (1000 identities, including revoked). Customer and subscription are unique. Revocation is persistent and irreversible in this version. Rotation invalidates the old invitation, including for downloads using a still-valid license. Expired invitations can be rotated if not revoked. Token files are created exclusively; do not reuse paths. Database transactions and token-file writes are not one atomic operation: if storage fails after issuance, rotate into a new file after operator reconciliation. Back up the database and signing key securely; never roll back to a stale database to restore revoked credentials. No key rotation or multi-host replication provided. Trusted local filesystem/operator and local clock required.

Run the server with the authenticated sandbox price/product, an explicitly verified Stripe API version, and the pinned original archive:

```sh
python -m server.run --db private/invitations.db --signing-key private/signing.key --archive professional-original.zip --price price_REPLACE --product prod_REPLACE --stripe-version 2026-09-30.preview --check-config
# Remove --check-config to serve on 127.0.0.1:8787.
```

Set `AEVRIX_STRIPE_TEST_KEY` securely beforehand; the runner accepts only restricted `rk_test_` keys. Configuration check does not contact Stripe. Direct API access and the API version still require a real acceptance test. The server revalidates the original archive SHA-256, rejects live evidence, and checks the invitation again after the entitlement lookup before sending a license or archive. The existing client uses independently provisioned trust JSON and the invitation entered interactively. See `README.md`, `README-beta.md` and `README-stripe.md` for the original local activation contract. The client cannot activate against a remote URL. Offline license validity can persist for up to 24 hours; already delivered bytes cannot be recalled. A revoke racing after the final authorization check may not stop a response already in progress. No DRM guarantee.

## Launch gates

The Stripe connector independently confirmed one active sandbox price: 1900 USD cents per month, licensed recurring, no live mode; `tax_behavior` unspecified. No API writes or payment creation. Hosted Checkout with a flat monthly price is the proposed path; before opening a checkout link, implement verified fulfillment tied to a paid subscription, authenticated customer ownership, idempotent durable onboarding, TLS, rate limits, secure secret storage and supported operational revocation. Confirm the appropriate tax obligations separately before real billing. Do not expose this local HTTP server on Render. Test a complete Stripe Checkout session in sandbox and positive/refunded/unpaid evidence through the actual runtime transport. Then review production license terms, dependency security, public HTTPS client, backup and recovery, and live account activation. No live checkout or automatic deployment is authorized here.
