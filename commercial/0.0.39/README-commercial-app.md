# Unified Sandbox commercial application — candidate

No listener, service creation, Stripe writes, or live mode. This composition is intended for a separately reviewed deployment, not an instruction to replace the existing Render service.

Use the existing private hosted configuration (README-hosted.md). Additional private environment inputs:
- AEVRIX_WEBHOOK_INBOX: absolute path of an existing, explicitly initialized private Inbox SQLite file.
- AEVRIX_CLAIM_DIR: absolute path of an existing private grant directory.
- AEVRIX_STRIPE_WEBHOOK_SECRET: signing secret from a Sandbox endpoint, held in secret storage.
- Existing AEVRIX_HOSTED_CONFIG and restricted AEVRIX_STRIPE_TEST_KEY remain mandatory.

WSGI factory: server.commercial_app:create_app(). Do not run the development test server in production. Startup preserves the hosted archive SHA-256 pin, key separation, audited registry and checkpoint requirements. The new receipt and claim stores must already exist. No network request or state provisioning is performed by startup. Price policy stays USD 19.00 per month, with the existing strict Sandbox checks.

Exact routing: POST /v1/stripe/webhook to authenticated receipt intake; POST /v1/claim to private capability recovery; POST /v1/license, GET /v1/download and GET /healthz to the existing Gateway. The three customer operations share the same audited registry, Stripe read transport, configured price and product, and gateway in-flight semaphore (default two). Receipt intake has its own separate semaphore. Claim and gateway admission windows remain separate (30 and 60 attempts respectively per minute by default); this is not a distributed or fair rate limit. Existing upstream ingress requirements apply to every endpoint: one process, verified TLS scheme and Host, raw HTTP header/target/framing controls, bounded connections and deadlines, no secret or response logging, and abuse controls. Healthz reports liveness only. The hosted configuration and persistent state require review before use.

## Actual local validation

Python 3.13.5, cryptography 46.0.4. 24 unchanged local files matched the exact Git blob hashes in parent 58bdfcef1921d43e462a9f885714abcbf446e3bb. New tested blobs:
- server/commercial_app.py 7b4908428b55275a580f62658406475aa9599089
- test_commercial_app.py 5742bfb92214dfe456ddfbfc2945c8c1b0126057

Six integration tests passed in 0.150s. All 59 tests in the available source subset passed in 1.895s (python -W error::ResourceWarning -m unittest discover -v, exit 0). The new tests invoke the composed WSGI routes directly using actual registry, gateway, Checkout validator, Stripe read adapter and Ed25519 verification. They cover signed receipt and duplicate, claim before/after receipt, idempotent retry, license, synthetic archive delivery/hash, refund/revocation, route separation, shared admission slots, storage failure and recovery, and actual hosted factory startup. The synthetic archive is refused by the real pinned hash; only the isolated startup test patches the pin to allow it. No production pin changed. Prior component TLS tests also ran in the subset; the new composed app test itself uses WSGI calls, not an external TLS connection.

Expected full combined suite: 231 tests (172 historical plus 59 automation). The historical suite and original archive were unavailable in this local subset, so the combined suite has not been run. No external Stripe calls, live credentials, actual customer identity verification, public Checkout, customer trust provisioning, automatic renewal, independent checkpoint operation or real hosted acceptance are established by these tests. Keep PR in draft until full regression and deployment review. No Render change or spending.
