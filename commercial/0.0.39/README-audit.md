# Commercial 0.0.39 — audit journal candidate

**Current status:** full local suite reported 160/160 passing; historical sections below describe intermediate milestones, not the current test count. See [full regression](../../recovery/commercial-0.0.39-full-regression.md) and [operational release gates](../../recovery/commercial-0.0.39-release-gates.md). Sandbox only.

First implementation for issue #21, not a validated release. The standalone module provides domain-separated HMAC-SHA-256 subject pseudonyms and record authentication, ordered sequence verification, and optional externally trusted prefix checkpoints. No raw subscription identifier or bearer credential is stored. Use a dedicated random 32-byte key, not a signing seed. Caller must own a BEGIN IMMEDIATE transaction and private SQLite database. No automatic migration or runtime integration yet. No claim of append-only storage against an administrator or key holder. A trusted external checkpoint is necessary to detect tail rollback; the module does not persist such checkpoints. Verification scans up to 10,000 records on each append, deliberately bounded but potentially slow; retention and rotation policy remain open. The six new unit tests are supplied but not executed in this change. Existing 127 tests are the previous baseline only.

Next: integration into invitation transactions, gateway authorization, private provisioning and checkpoint CLI; concurrency, capacity, storage failure and full regression testing before merge. No deployment or billing change.

## Integration candidate

Explicit offline migration with Invitations.enable_audit creates schema v2, and updated v0.0.39 registry instances reject a missing or incorrect audit key. Successful invite, rotate and revoke mutations share a transaction with their audit record. Gateway records admitted authenticated or denied access attempts before returning a successful response; final invitation validation is under the audit write lock. The event describes authorization, not confirmed network delivery. Global pre-admission rejections are intentionally not journaled to limit abuse. Old binaries must be stopped: schema-version checking in old code occurs only at construction. An audit failure rolls back mutations, including revocation; stop serving and reconcile if the journal fails. No key provisioning CLI or checkpoint persistence yet; loopback server is not audited and cannot use v2 through its unmodified launcher. Four integration tests added but not run.

## Operator commands

Stop all legacy workers and back up the private database before migration. Generate a unique random audit key per registry; never reuse a signing seed or a key from another registry. On POSIX the parent must be owner-only and key/checkpoint files must be regular and owner-only. On Windows configure private ACLs separately. Example paths below must reside in existing private directories:

```sh
python -m server.audit_ops generate-key --output /private/audit.key
python -m server.audit_ops enable --db /private/invitations.sqlite --key /private/audit.key
python -m server.audit_ops checkpoint --db /private/invitations.sqlite --key /private/audit.key --output /independent/checkpoint-001
python -m server.audit_ops verify --db /private/invitations.sqlite --key /private/audit.key --previous /independent/checkpoint-001
python -m server.admin --db /private/invitations.sqlite --audit-key /private/audit.key --audit-checkpoint /independent/checkpoint-001 revoke --subscription sub_EXAMPLE
```

Checkout also accepts --audit-key and --audit-checkpoint. Checkpoints must be retained in independent trusted storage, with monotonically advancing versions; the operator must supply the latest known checkpoint when reopening the database. The file alone cannot prove freshness if an attacker controls both stores. Keep the key and checkpoint backups separate. The checkpoint export is exclusive, not an automatic rotation mechanism. WSGI setup can use open_registry; do not use the legacy unaudited loopback launcher for audited operation. No production rollout.

Targeted local test: four audit_ops unit tests passed on Linux with exact prior audit.py, invitations.py and license_guard.py Git blobs, and a minimal Denied exception stand-in for beta.py. This is not the full suite or gateway runtime validation. Admin and Checkout flag wiring not tested. Fourteen new audit tests now supplied, four executed in this limited harness. Stop all service ingress if auditing or revocation fails, preserve evidence, and reconcile before reopening; never silently reset the audit database.

## Targeted validation update

16/16 audit tests passed with real beta and license guard modules; 64 concurrent invitations and subscription grammar regression included. See [validation](../../recovery/commercial-0.0.39-audit-validation.md). Full regression and gateway testing remain pending.

## Audited recovery inventory

The snapshot CLI supports v2 using --audit-key and --audit-checkpoint. Supply the latest trusted checkpoint. Audit verification and inventory selection share one SQLite read transaction; invalid chain or checkpoint prevents export. Restore-denied remains a separate v1 registry with every recovered identity permanently revoked. It does not restore a chain or tokens. Preserve the original journal and independent checkpoints; do not silently reset a chain. Five new recovery tests passed; 21 targeted tests passed in total. See [validation](../../recovery/commercial-0.0.39-recovery-validation.md).

## Capacity reserve and emergency stop

The audit chain is limited to 10,000 rows. Ordinary events stop at 9,000; the remaining 1,000 slots are reserved for successful revocations with a subject, matching the maximum number of registry bindings. Repeated revocations of already revoked identities do not create rows. The verification CLI exposes ordinary_remaining and total_remaining. Start maintenance well before the ordinary limit (suggested alert: 8,000 records, or fewer if traffic is high). This is a logical row reserve, not disk-space preallocation. It does not protect against disk-full, database corruption, stale checkpoints, malicious internal callers or earlier journals already above 9,000. Authentication alone can still succeed at the ordinary limit; no license or download success should be returned if gateway audit authorization cannot commit. Unauthenticated admitted requests can consume ordinary capacity; production ingress abuse controls remain essential. On audit write/verify or revocation failure, stop all ingress/workers, preserve database and latest independent checkpoints, repair storage and verify before resuming; use separate fail-closed recovery only after explicit reconciliation. Do not silently reset or truncate the chain. There is no automated archival/rotation or hosted monitoring yet. 24 targeted tests passed including the 9,000-record boundary using a constructed authenticated fixture. Full regression and gateway tests remain pending.

## Gateway validation and abuse control

Unauthenticated and pre-admission or per-identity rate-limited requests are no longer persisted in the commercial chain; ingress must separately collect bounded security telemetry without credentials. This reduces anonymous journal exhaustion but does not prevent abuse by authenticated admitted users. The historical loopback server rejects audited registries. record_access checks the schema under its transaction even for a legacy registry object. Stop old binaries before migration. 30/30 targeted tests passed, including six direct WSGI tests with actual Ed25519 signing, synthetic entitlement and synthetic archive. This is not network TLS or hosted acceptance. Full prior regression and operational rotation remain pending.

## Loopback TLS acceptance and legacy recovery regression

31 audit tests and seven original recovery tests passed together (38/38, 2.318s). Real local TLS with generated CA trust, actual remote_client.Client and audited Gateway; Ed25519 signature verified, synthetic archive delivered with fixture digest pinned in test only, audit append failure returned 503 without replacing the license, synthetic refund returned 403 preserving downloaded bytes, revocation returned 401. No Stripe calls, production ingress, actual Professional archive or hosted renewal exercised. 120 of the original 127 tests remain to be rerun; expected full suite 158. See [validation](../../recovery/commercial-0.0.39-tls-validation.md).

## Activation and license regression update

65/65 tests passed in the retrieved local subset (31 audit + 7 recovery + 11 activation + 16 license/Advisor CLI); 10.288s, 22 source/data Git hashes verified. 93 of the expected 158 tests remain. See [validation](../../recovery/commercial-0.0.39-license-regression-validation.md). No runtime or deployment change.

## Advisor and Stripe regression update

89/89 local subset tests passed (10.249s): 65 prior tests, 19 original Advisor tests and five original Stripe adapter tests with synthetic evidence. One adapter test requiring the original archive was not executed. 69 of 158 expected tests remain. [Validation](../../recovery/commercial-0.0.39-advisor-stripe-regression.md). No functional code change.

## Admin and Checkout CLI regression

101/101 local subset tests passed in 10.809s: 89 prior, seven historical Checkout, three historical launcher configuration tests, two new audited CLI tests. Actual admin and Checkout entry points, real SQLite and HMAC, synthetic Stripe transport. No runtime changes. Expected suite 160, 59 unexecuted. The original archive can be retrieved in encoded form by the GitHub connector but has not been transferred to the test environment. [Validation](../../recovery/commercial-0.0.39-cli-regression.md).

## Invitation and signing-key regression update

114/114 local selected tests passed in 10.273s (33 audit + 81 original tests), including seven additional invitation registry and six additional key preparation tests. Four newly retrieved files matched Git blob hashes. 46 of 160 expected tests remain. No archive substitute, runtime change, hosted acceptance or billing action. [Validation](../../recovery/commercial-0.0.39-rotation-regression.md).

## Original archive recovered

The original Professional ZIP was transferred from the private repository, verified against both Git blob and pinned SHA-256, and passed ZIP integrity verification. 127/127 tests in the local subset passed (17.498s), including 13 additional historical archive-dependent tests. 33 audit and 94 historical tests executed; 33 of 160 expected tests remain (gateway, remote client, acceptance and replay). [Validation](../../recovery/commercial-0.0.39-archive-regression.md). No runtime or billing change.

## Full local regression — completed

All 160 tests passed in a single run on Linux (24.105s, exit 0, zero skips): 127 historical and 33 audit tests. All 43 Python/data/archive files match the tested Git tree. Original archive SHA-256 verified. Local TLS and synthetic/replayed Stripe evidence only; production ingress, hosted renewal, operational checkpoint/retention and storage controls remain release gates. [Full validation](../../recovery/commercial-0.0.39-full-regression.md).
