# Commercial 0.0.39 — targeted gateway hardening

Local Linux: python -m unittest discover -v in the targeted audit source directory. Ran 30 tests in 1.446s — OK. Six new tests exercise direct WSGI with real Ed25519/SQLite/HMAC, synthetic evidence and synthetic archive: licence/download/refund, failure before release, unauthenticated and rate-limited traffic not filling chain, capacity/refusal/revocation, legacy loopback refusal, stale legacy access refusal. Previous 24 reran. No socket TLS, original archive validation, Stripe or hosted delivery. Retrieved gateway, remote_client and activate files matched exact prior Git hashes before modifications. Exact tested changed Git blobs:
- commercial/0.0.39/server/gateway.py: 5fb9a24502547f106ff5a2cc2ffafb4f8d402204
- commercial/0.0.39/server/beta.py: c372f26012f384a64222d09538b23b02081e62ad
- commercial/0.0.39/server/invitations.py: b04e7e57e7d2d7bd3ed42332c2cf9ff5da5276ac
- commercial/0.0.39/test_audit_gateway.py: 959f851543969fd03da5f14bee56b5030b32afe1

Full prior 127-test suite remains outstanding, 157 expected tests total. Old binaries must be stopped; separate ingress security telemetry, external checkpoints and operational journal maintenance remain required. No deployment or cost.
