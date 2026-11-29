# Commercial 0.0.39 — audited registry recovery compatibility

Reproduced prior defect on exact recovery.py blob 23530b708cb17673ce9dff8c2c15ab9506455eb8: snapshot on schema v2 failed with "unsupported registry".

Fix: use the registry's audit-mode verification inside the same read transaction as the inventory query. Snapshot CLI now accepts --audit-key and --audit-checkpoint. Existing v1 snapshots remain compatible. Restore-denied is unchanged: a fresh v1 registry with all recovered identities permanently revoked; no previous tokens or audit chain are restored. Preserve the original journal and trusted checkpoints independently; any new audited registry requires separately documented re-provisioning and a new chain/key. This is not a complete disaster-recovery backup or automatic revocation of offline licenses.

Local execution on Linux, Python 3.13.5, cryptography 46.0.4, SQLite 3.46.1:
python -m unittest -v test_audit test_audit_registry test_audit_ops test_audit_concurrency test_audit_recovery
Ran 21 tests in 0.761s — OK (16 prior targeted tests rerun + 5 new). No skips.
New checks: audited snapshot and denied restore, tampered chain refusal, rollback refusal against external checkpoint, CLI key requirement and exclusive output, legacy snapshot.
Tested changed blobs:
- server/recovery.py c5339aa5953a42843968679aa8e2b1f59d1785ad
- test_audit_recovery.py f05693677c2bb8dec47cae772af9b34b2cb74ef4
Unchanged dependencies and previous test files matched recorded Git blob hashes. No network, Stripe, deployment, or charges. Full previous 127 tests and gateway acceptance remain outstanding; 148 expected total, not 148 validated.

Remaining release concern: audit capacity or disk failure blocks revocation as well as access. Stop ingress on such failure, preserve evidence, and reconcile before reopening. A bounded journal is not a substitute for a tested retention/rotation and external checkpoint policy.
