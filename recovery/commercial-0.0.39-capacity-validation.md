# Commercial 0.0.39 — audit capacity validation

Local Linux run with actual previously retrieved modules, no stand-ins:
python -m unittest -v test_audit test_audit_registry test_audit_ops test_audit_concurrency test_audit_recovery test_audit_capacity
Ran 24 tests in 1.381s — OK. No skips or failures. 21 prior targeted tests rerun, three new capacity tests. Real 9,000-row threshold tested using a constructed valid HMAC chain (not 9,000 network requests). Reduced-limit tests verify atomic refusal of ordinary operations, successful and idempotent revocation, and denial of failed/anonymous revocation records in reserve. CLI exposes remaining ordinary and total capacity.

Exact tested changed Git blobs:
- commercial/0.0.39/server/audit.py: 7c7ea61e1b8b211cf340732a4ff6c3c0159ff46c
- commercial/0.0.39/server/invitations.py: 4b66d13f45b8a54665ea481cd83f44729bfb5471
- commercial/0.0.39/server/audit_ops.py: 81a6a541494b815403c1d8efe0c335dba0126107
- commercial/0.0.39/test_audit_capacity.py: 8b3b2f76846a9fc93557467609f80c3fd7b9ebdc

Limitations: no disk allocation guarantee; no automatic archival, rotation or hosted monitoring; earlier journals above ordinary capacity may lack full reserve; pre-auth abuse can still fill ordinary records; full gateway/127-test regression not run. Expected total suite 151, only 24 verified here. On storage or audit integrity failure stop ingress, preserve evidence, and reconcile before resuming. No payments, deployment or additional costs.
