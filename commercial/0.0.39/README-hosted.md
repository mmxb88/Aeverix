# Hosted audited sandbox — startup preflight

Private sandbox only. No automatic migration, listener, payment or service creation. Use the existing local admin tools to provision a private schema-v2 invitation registry, dedicated random 32-byte HMAC key and distinct raw 32-byte Ed25519 signing key. Stop legacy writers during migration. Export the latest trusted checkpoint to independently controlled storage. Use owner-only directories and files on POSIX, equivalent private ACLs on Windows. The checkpoint must be in a separate directory; this check does NOT establish independent control, freshness or different physical storage. Never generate a replacement checkpoint from a suspected rolled-back database.

Example private configuration JSON (replace all example values; absolute paths; do not commit configuration or credentials):

```json
{
  "db": "/private/state/registry.db",
  "signing_key": "/private/state/signing.key",
  "audit_key": "/private/state/audit.key",
  "checkpoint": "/independent/checkpoints/latest",
  "archive": "/private/release/professional-original.zip",
  "price": "price_EXAMPLE",
  "product": "prod_EXAMPLE",
  "stripe_version": "2026-09-30.preview",
  "origin": "https://sandbox.example.invalid"
}
```

Supply the restricted Stripe **test** key as AEVRIX_STRIPE_TEST_KEY using the host's secret management. Set AEVRIX_HOSTED_CONFIG to the private config path. From commercial/0.0.39, run:

```sh
python -m server.hosted --config /private/config.json
```

Exit 0 means local startup checks passed, not Stripe connectivity or readiness of external TLS. Exit 3 means denied/unavailable. The WSGI factory is `server.hosted:create_app()`; call once in a single-process WSGI host. No server dependency, proxy or service is provisioned here. The independently trusted ingress must provide verified HTTPS scheme, correct Host, reject ambiguous request targets and duplicate/framing headers, redact credentials, and prevent bypass of ingress. Do not blindly trust client-forwarded headers. Multiple WSGI processes would bypass the in-process admission budget; do not use them with this candidate.

Startup checks require valid configuration, restricted test credential, distinct key material, authenticated audit journal and supplied checkpoint, pinned archive and explicit HTTPS origin. Startup is denied at 8,000 audit rows. This is a startup threshold, NOT a dynamic monitor: the running gateway continues to enforce its ordinary limit of 9,000, reserving 1,000 rows for revocation. Check capacity externally, stop ingress and perform maintenance before the threshold. Checkpoint is loaded once at startup; coordinate checkpoint refresh and restart with a trusted operator. Health endpoint only indicates liveness, not Stripe/storage readiness.

Before any deployment: rehearse independent checkpoint freshness/rollback and storage-full recovery; establish operational retention and durable private storage; verify trusted ingress and restricted single-process operation; complete hosted sandbox initial/renewal/refund/revocation acceptance; do not enable live billing. Current runtime denies live mode. See recovery/commercial-0.0.39-release-gates.md.

## Local storage rehearsal and hosting decision

171/171 local tests passed (23.909s), including three additional storage rehearsals: restart of the WSGI factory after revocation, newer checkpoint refusal of an older SQLite backup, missing database refusal without automatic recreation, actual SQLite SQLITE_FULL under a test-only page quota/trigger, no partial audit or revocation mutation, successful revocation after removing test pressure. If a revocation fails, the previous token can still authenticate; stop ingress immediately and reconcile before restarting. The local rehearsal is not a physical disk-full or hosted persistence test. Render free web services cannot persist local SQLite across restart/spin-down/redeploy; do not use them for commercial state. See [Render free limitations](https://render.com/docs/free) and [persistent disks](https://render.com/docs/disks). Existing sandbox and public website left unchanged. No paid storage provisioned. A separately controlled durable state directory and independent checkpoints remain required.

## Audited renewal rehearsal

172/172 local tests passed (25.776s). A new end-to-end test uses the actual HTTPS loopback WSGI factory, client, original pinned Professional archive, and an injected Stripe GET fixture with a controlled clock. It checks initial activation/download, expired invitation and license, operator invitation rotation, unpaid then paid renewed invoice, new license with maximum 24-hour lifetime, renewed download, partial refund denial, and revocation. 27 injected calls and nine authenticated audit records; no Stripe network request. An existing downloaded archive is not remotely erased and previously issued offline licenses are not instantly invalidated. Invitation rotation is an operator action, not automated renewal. Hosted Stripe Sandbox acceptance remains pending. See recovery/commercial-0.0.39-hosted-renewal-validation.md.

## Owner-PC storage rehearsal — Debian WSL2

On November 29, 2026, the operator returned the console output for `python3 -B -m unittest -v test_hosted_storage`: **3/3 passed in 0.445 s**. The fixture reopened the same SQLite database with a new gateway factory, denied the revoked credential with HTTP 401, and rejected an older database under the current audit checkpoint. A missing database was not recreated, and simulated SQLite capacity pressure failed closed. These are synthetic tests in the operator's local Debian filesystem: no Stripe API calls, public ingress, separate process or machine restart, or externally hosted storage. The direct HTTPS Stripe Sandbox renewal is separate from this persistence rehearsal.

## Owner-PC process restart — Debian WSL2, loopback HTTPS

On November 29, 2026, the operator supplied the successful JSON from a separate restart rehearsal. The first process (PID 933) issued a licence and served the archive over local TLS; the client verified its pinned SHA-256. The first process exited before the second (PID 934) opened the same synthetic SQLite registry after revocation. The second denied the previously allowed download with HTTP 401 and exited. A third startup check refused an older SQLite backup against the post-revocation checkpoint without replacing the current database. The test used synthetic Stripe responses, with zero Stripe network calls. This is evidence of local process-level persistence, not a system reboot, a public endpoint, external hosting, or persistence of the separate real-Stripe pilot's database.

## Render private service — synthetic persistent-volume rehearsal

On November 29, 2026, the isolated Render private service (one Starter instance, Oregon, 1 GB mounted at `/var/data`, automatic deployments disabled) deployed source commit `7bccc7812822fc3e48be41537877b51daacfbf4e` and went Live. At 21:36:23 UTC the first instance issued a lab licence, verified the archive SHA-256 over loopback TLS, and persisted the SQLite revocation and checkpoint. A manual redeploy of the same commit replaced the instance. At 21:37:24 UTC, the second instance recovered the first instance's boot marker from disk, denied the revoked download with HTTP 401 and rejected the older SQLite backup under the newer checkpoint. Render logs show different instance IDs and the matching boot marker. Both deployments reached Live, with no public service URL and zero Stripe network calls in the rehearsal.

The synthetic checkpoint was on the same disk, so this did not validate a separately controlled restore checkpoint. The running service is a test harness, not a customer-facing licensing gateway. Hosted Stripe authentication, independent checkpoint recovery, production ingress and actual collection are not enabled. The previously published website was not changed.

## Render private Shell — direct Stripe Sandbox renewal

On November 29, 2026, the operator ran the authenticated, read-only Stripe pilot from the existing private Render service, deployed at `a8f7f5e35ed958ef4979e3fbbf23c9b5536f72bd`. The redacted console output reported `phase: proof`, `ValueError`, no HTTP error, and zero Stripe writes. Source review confirms that `proof` is entered only after the direct HTTPS run returns: the existing paid Sandbox renewal, signed licence, pinned archive and local revocation checks completed. The failure was subsequent, during receipt output: the private-file helper requires an owner-only parent, while the wrapper attempted to write at the disk mount root. No successful JSON receipt was recovered from this run; no call count is asserted. The repeat-run wrapper was corrected to write into the existing owner-only directory and report receipt errors separately (commit `76925ffbe4e93315a733af9ff653f16ee6119290`). No second credentialed run is necessary to establish the completed checks. This was a one-off private Shell exercise, not automated customer fulfilment, a public service, an independent checkpoint restore or live billing.
