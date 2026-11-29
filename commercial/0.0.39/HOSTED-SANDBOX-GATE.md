# External Sandbox host: acceptance and stop conditions

Status: prepared, not deployed. The existing local renewal and local TLS process-restart evidence in README-hosted.md does not close this gate.

## Host decision

Use an already authorized private Linux VM with persistent block storage and a verified zero incremental cost. Do not open customer ingress to test storage. Render Free and Koyeb Free cannot retain this gateway's local SQLite file across service replacement. Railway Free can preserve a volume, but the available account has one shared workspace already carrying other services; do not add this workload against that shared quota. Cloudflare Workers do not preserve Python's filesystem. Porting the registry to Durable Objects changes the transactional, SQLite-full and checkpoint semantics; it is outside this acceptance. A new Google Cloud or Oracle account with billing setup is not a zero-cost authorized deployment.

References: [Render Free](https://render.com/docs/free), [Koyeb Free](https://www.koyeb.com/docs/reference/instances), [Railway Free](https://docs.railway.com/pricing/free-plan), [Cloudflare Python filesystem](https://developers.cloudflare.com/workers/languages/python/stdlib/), [Google Free Tier](https://docs.cloud.google.com/free/docs/free-cloud-features), [OCI signup conditions](https://www.oracle.com/cloud/free/faq/). Account eligibility, capacity and permissions must be checked before applying anything.

## Host acceptance sequence

1. Record the exact source commit and verified release archive hash. Transfer only approved private files through the host's authenticated management connection. Use an unprivileged service identity and a persistent, owner-only state directory. Create separate disposable state with synthetic identities; never copy the owner's local keys or database.
2. Keep the gateway at one worker behind the private test ingress. Bind to loopback or a private network, never a public service URL. For operator-only testing, use an authenticated tunnel to the existing management endpoint and pin the test TLS CA and hostname; do not turn off TLS verification. Do not enable Stripe, Checkout, webhooks or outbound provider requests for this rehearsal.
3. Record the state filesystem and service PID. With synthetic entitlements issue a signed lab licence, download over TLS, verify the pinned SHA-256, then take a consistent SQLite backup. Revoke the lab invitation and commit the authenticated checkpoint. Keep a trusted copy outside the VM restore boundary, controlled by a separate operator or credential; do not treat a second directory on the same volume as independent.
4. Stop just the sandbox service. Verify the old PID exited, then restart with the same volume, service identity and post-revocation checkpoint. Verify the new PID, same database, and HTTP 401 for the same previously allowed download. As a separate cold-start test, point a temporary configuration at the pre-revocation copy and the trusted new checkpoint; require startup refusal. Never restore an old copy over the active test state.
5. Without changing network access, collect a sanitized result: test date, commit, platform, volume survived restart, PID changed, SHA-256 matched, revoked download denied, stale copy denied, zero production calls; no storage paths, tokens, certificates, identities or account details. A later test of Stripe on that host requires its own Sandbox-only credential injection and positive verification; do not claim it from the fixture.

Stop on unclear cost, lack of a separately trusted checkpoint, any public ingress, a shared production quota, or unavailable private deployment credentials. Do not start a free trial, upgrade, or change a different service to satisfy the test.

## Render receipt persistence, 2026-11-29

The operator ran a storage-only self-test in the private Render Shell after deployment `dep-dc69snl6e07s73d98g50` went live with commit `76925ffbe4e93315a733af9ff653f16ee6119290`. The deployed `write_new` helper created a unique synthetic JSON file in the same owner-only volume directory used for Stripe receipts. The operator supplied `receipt_selftest=ok`: the test read back the exact bytes and removed only its own temporary file. No Stripe call, credential input, or renewal rerun was involved.

This confirms the corrected receipt write/read path. The earlier genuine Stripe Sandbox renewal execution reached the receipt-writing phase but failed to save its original JSON report. This storage-only test did not recreate that report, test a public endpoint, or validate an independent recovery checkpoint.

## Encrypted recovery rehearsal, 2026-11-29

Executed in isolated Linux with synthetic data against the Commercial 0.0.39 hosted-storage fixture from `ff7257be64189a503bae7f4613abba0dbaf335ae`. SQLite online backups of pre- and post-revocation states were encrypted with AES-256-GCM into a separate temporary filesystem. The post-revocation HMAC checkpoint was held on that separate mount outside both restored database files; the encryption key was not included with the backups. Both decrypted copies passed `PRAGMA integrity_check`. The restored current state kept the license revoked (HTTP 401); the authentic but stale copy was refused by the audit check. Modified ciphertext failed authentication. SHA-256 of the temporary current ciphertext: `9c751bc35e0729cb58f7f9bfaa688c943c8a5fe5e3571a7633e4a52a660836bb`.

This was a one-host synthetic rehearsal, not a durable off-host Render backup. Temporary material was cleaned up; no Render volume, actual Stripe data, or real keys were read or modified. The next gate is verified durable off-Render storage and an isolated restore of the Render synthetic state under a checkpoint controlled separately from the volume.
