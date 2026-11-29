# Commercial 0.0.39 — audited loopback TLS and recovery regression

Base commit d5df51fab77874a22ba94f5b2afa2c0a78ca5213. Linux/Python 3.13.5. Existing audit modules and seven audit test files matched their Git blob hashes. Added test_audit_tls.py, Git blob 08f087465a86d39c4b68be335bba738b3d784963. Retrieved unchanged historical test_recovery.py, Git blob 2721e5fd7f7af63a6f03d0c4580ead9b80484400.

Executed python -m unittest discover -v in the local subset:
- 30 existing audit tests: passed.
- 1 actual HTTPS loopback test: passed.
- 7 unchanged original recovery tests: passed.
- Final run: Ran 38 tests in 2.318s — OK, zero skips/failures.

TLS uses a locally generated certificate with IP SAN and independent explicit client trust, real WSGI socket transport, actual Ed25519 verification, SQLite audit chain. Archive digest is patched only in the test to a synthetic fixture; entitlement is synthetic. Successful activation/download, 503 on simulated append failure preserving existing license, 403 on simulated refund preserving archive, 401 after revocation, final chain length five. No Stripe calls. No production deployment or charges. Runtime unchanged from base commit. Full suite expected 158; 120 prior tests remain unexecuted. Original archive, hosted renewal, production ingress and operational storage/retention remain unverified.
