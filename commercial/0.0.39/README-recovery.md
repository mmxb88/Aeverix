# Commercial 0.0.37 — fail-closed recovery inventory

This is an operator-only disaster-recovery aid for the existing sandbox SQLite invitation registry. An older full SQLite backup can contain a token revoked after the backup; restoring it directly could reactivate that token. This tool deliberately trades availability for denial of every previously issued invitation. The 0.0.36 runtime and original Professional archive are unchanged.

## Capture and recover

Run from a trusted operator machine with private directories (0700, files 0600 on POSIX; independently enforce equivalent ACLs elsewhere). Capture a bounded, transaction-consistent inventory of identities, creation/expiry times and revocations. It contains **no invitation token or token digest**, license or signing key. It does contain private customer/subscription identifiers; encrypt at rest, restrict access, retain only necessary copies, and store the reported SHA-256 separately via a trusted channel.

```sh
python -m server.recovery snapshot --db private/invitations.db --output private/inventory.json
python -m server.recovery restore-denied --inventory private/inventory.json --sha256 APPROVED_SHA256 --output private/recovered-denied.db
```

The output files must not already exist. The tool uses a private temporary directory and exclusive hard-link publication on the same filesystem (filesystem must support hard links). It syncs file data and, on POSIX, the destination directory. It never overwrites the current database or inventory. If a post-publication fsync fails, inspect the destination before retrying; ordinary failures clean temporary files, a crash can leave them behind. SHA-256 detects mismatches against a separately trusted digest, not malicious modification of both backup and digest. Snapshot is a metadata inventory, **not a full SQLite backup**. Neither backup encryption nor remote durable storage is supplied.

`restore-denied` creates a separate schema-v1 registry with every recovered row permanently revoked, preserving earlier recorded revocation times and replacing token digests with random unreachable values. No pre-incident invitation can authenticate, even if its identity was omitted by an old inventory. The existing admin CLI cannot rotate or reissue an included revoked identity. This is intentionally NOT automatic customer recovery. Keep the original registry offline; do not replace the live database or reopen issuance until the operator reconciles all identities and revocations against authoritative post-snapshot records, validates current paid entitlements and approves a fresh credential recovery procedure. Identities missing from the inventory require independent reconciliation; the restored database cannot establish their historical revocation status. A paid customer may require manual support or a later reviewed migration. Already issued offline licenses may remain valid until expiry; old downloaded bytes cannot be recalled. No modification to Stripe, signing keys, or the original archive. Never restore an old full database directly to a live service.

## Validation

`python -m unittest -v test_recovery` verifies no credentials in inventory or CLI output, stale snapshot denial, preservation of revocation times, exclusive outputs, symlink/private mode refusal, tampering/duplicate identity/duplicate field/clock rejection and concurrent captures. Local synthetic records only. No real database backup, public gateway deployment, external durability, authenticated Stripe acceptance or commercial license change claimed.
