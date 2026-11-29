# Commercial 0.0.39 — hosted sandbox preflight candidate

Source base: 66d0381a16619bf53e8152d75c159c5804ce58c2. Independently reran the original 160-test suite against the locally retained 43 Python/JSON/ZIP files, whose Git blob hashes match the prior full-regression manifest. Original archive SHA-256 2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195. Linux, Python 3.13.5, cryptography 46.0.4, SQLite 3.46.1.

Actual execution:
- Existing suite: 160 tests in 25.077s, OK, exit 0.
- New hosted tests: 8 tests in 0.165s, OK, exit 0.
- Combined suite: `env -u AEVRIX_STRIPE_TEST_KEY python -m unittest discover -v` — 168 tests in 23.840s, OK, exit 0. No skips.

New source blobs tested:
- server/hosted.py: cb3377da27127b031badce3a44a5e818a3fc8f34
- test_hosted.py: 81ca1641b479996a420ac27f1495a48ee750af2d

New tests cover startup without network reads, direct WSGI authorization with injected synthetic entitlement and audit commit, refusal of live/full-access credentials, malformed configuration, legacy schema or invalid checkpoint, key reuse, colocated checkpoint, bad archive pin and startup maintenance threshold (reduced threshold in fixture), POSIX permissions and CLI/factory wiring. No external HTTPS or actual hosted acceptance, Stripe call, billing, deployment or additional expense. Existing runtime files unchanged.

This is a proposed private sandbox hosting entry point, not a production release. See README-hosted.md for constraints.
