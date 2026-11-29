# Commercial 0.0.39 — administrative and Checkout regression

Source commit 7bdb6cd4ab4251e911f75bcecce7e423e1c936b6. Linux, Python 3.13.5, cryptography 46.0.4, SQLite 3.46.1.

Retrieved files, exact local Git blob hashes:
- server/admin.py 9a2ae1945986f46058541883d2504b6ded64e0f8
- server/checkout.py 24fd493583a595873e517eb925d2db6ea3b75847
- server/run.py a307425373c4e5d02deaf510108991e2a6c9f702
- test_run.py dd88db8a88e0684b19706e31868dfb1e25d4e41d
- test_checkout.py 8c2031aefd4a96dd9765965006d31026b0416216
- new test_audit_cli.py e1a41dc82c2600b1899179af911de21bfba7df1a

Combined local execution: 101 tests in 10.809s — OK, no skips or failures. 89 prior subset tests plus seven historical Checkout tests (concurrent, line_mutations, live_and_path_refusal, missing_fields, replay_revoked, session_mutations, unavailable), three historical launcher tests (invalid_credentials, key_permissions, reject_invalid_archive_key_and_port), and two new audited admin/Checkout CLI tests. Actual SQLite, HMAC and CLI; Stripe uses injected synthetic fixture transport, no network requests or actual credentials. Missing/wrong audit key denied before transport creation; correct key/checkpoint allows issuance, rotation and revocation; replay denied without additional audit record.

Expected full suite 160 (127 original + 33 audit); 101 executed, 59 unexecuted. Archive still absent locally, though connector returned base64 for its existing Git blob d416aa22ebc36263f2202ed2c6a161d939ee30ca. No local archive digest verification. No functional code changes, deployment, workflow run, Stripe operations or added costs. Keep draft until full suite and release checks pass.
