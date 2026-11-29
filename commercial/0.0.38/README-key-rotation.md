# Commercial 0.0.38 — controlled Ed25519 key rotation

Private sandbox operator tooling. Existing server, v1 license format, client and original Professional archive are unchanged. The procedure prepares a new signing key and an independently verified client trust configuration; it is not an automatic rollover protocol, an account identity system, or a live-mode release.

## Planned cutover

1. On a trusted private administrator host with restrictive directories (0700 / equivalent ACL), stop issuing licenses if compromise is suspected. Generate a **new** 32-byte Ed25519 seed in a previously unused private file:

   ```sh
   python -m server.key_rotation generate --output private/signing-next.key
   ```

   The JSON output contains only the schema, raw public key hex and SHA-256 of the 32 raw public-key bytes. The seed is never printed. Store the new seed securely; never commit it. Record the new public key and fingerprint through an independently authenticated operator channel. Do not trust a fingerprint obtained solely from the endpoint being rotated or from an old potentially compromised signing key.
2. Prepare each customer's new trust configuration independently, preserving all identity fields, sandbox flag and (for the HTTPS client) exact origin. Example placeholders:

   ```sh
   python -m server.key_rotation prepare-trust --source private/trust.json \
     --output private/trust-next.json --public-key PUBLIC_HEX --sha256 VERIFIED_SHA256
   ```

   Both inputs are public values, not secrets. The original file remains untouched. The new file must not exist. The tool accepts the original plain v1 trust JSON or the remote client's `{origin, trust}` configuration, refuses duplicate fields, invalid configuration, mismatching fingerprints, same key, and live mode. It does not authenticate the operator's communication channel or prove ownership of the old trust configuration.
3. Schedule a coordinated server restart with the new `--signing-key` path (see README-commercial.md) and the same verified private registry and archive. Do not run old and new signing instances concurrently. The existing server accepts only one signing key. Check configuration and perform a sandbox acceptance before allowing access; the standalone preparation tool does not touch a server. Use a separate new license output path with `activate.py` or `remote_client.py activate` and the new trust file. An invitation must be valid; the server checks current Stripe entitlement again. No old license is required to request renewal. Verify the new license and download before selecting the new trust/license pair for use. The original advisor expects the plain v1 trust file. Never treat an HTTPS connection config as the advisor's trust file. For the HTTPS client prepare its own config separately from the same authenticated new key.
4. Revoke or rotate invitations separately if needed; key rotation alone does not invalidate bearer invitations. Keep the old key offline for the agreed retention policy; if suspected compromised, do not use it for rollback or sign new licenses. Retire old trust files and old licenses from active use after the successful cutover. A planned rotation may interrupt unprepared clients until their trust is reprovisioned. Previously downloaded software cannot be recalled; old trust and old offline licenses can remain usable until expiry (up to 24 hours, assuming trusted local clock); a compromised signing key can forge more tokens while trusted. There is no instant remote revocation or guaranteed erasure from backups. No automated two-file atomic migration or overlapping key acceptance is claimed.

## Safety and verification

Outputs use a private temporary file, exclusive same-filesystem publication and file/directory synchronization; existing files are not overwritten. Trusted local filesystem and administrator are required; not protection from a malicious same-user process. On Windows apply private ACLs; POSIX permissions tested locally. If synchronization fails after publication, inspect the existing output before retrying with a new filename. Fingerprint matches only the independently supplied expected value, not provenance by itself. Seven new tests cover safe seed creation, configuration preservation, invalid/mismatched trust, permissions and exclusive output, CLI redaction and actual loopback restart/renewal with the recovered client. Old-key signatures are denied by new trust and new server; positive activation and direct beta archive verification succeed; synthetic refund and registry revocation block new issuance. Full suite 127 methods passed on Linux; no Stripe HTTPS, hosted gateway, Windows runtime, automated subscription renewal or real customer key rotation tested. No expenses, payment, deployment or license changes.
