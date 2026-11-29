# Hosted sandbox — local storage and rollback rehearsal

Base 0d5d4c5c60b756fc8f483119562e194279285cfa. Existing hosted.py, invitations.py and test_hosted.py local Git hashes checked against the prior candidate. New test_hosted_storage.py Git blob 00312db49273ab52608f12c4ed5cbbdb5436e32f. No runtime code change.

Executed locally:
- python -m unittest -v test_hosted_storage: 3 tests in 0.103s, OK.
- env -u AEVRIX_STRIPE_TEST_KEY python -m unittest discover -v: 171 tests in 23.909s, OK, exit 0.

New tests use real SQLite, HMAC, original archive and synthetic Stripe fixtures. SQLite backup made before revocation, checkpoint advanced after revocation; reopened gateway refuses the revoked token without Stripe reads, restored old database fails the newer checkpoint. Missing database fails without recreating state. Test-only trigger requests a large allocation under SQLite max_page_count quota; actual SQLITE_FULL on revoke, HTTP 503 with empty body on license issuance, transaction and audit unchanged. After removing the test constraint, verification and revocation succeed. No physical disk saturation, process crash, actual hosted reboot or independent storage control proven. On revocation failure prior token may remain valid; stop ingress and reconcile immediately. The checkpoint only detects rollback relative to the latest trusted external prefix.

Read-only Render inspection: existing free sandbox service aevrix-sandbox-validation references branch feature/render-sandbox-probe in a different repository from current private candidate. No configuration change. Render docs https://render.com/docs/free and https://render.com/docs/disks state local files are ephemeral on free web services and persistent disks require paid services. Do not use free local SQLite for customer state. A durable host under operator control or separately authorized persistent infrastructure is required. No new service, paid disk, deployment, credential or Stripe action. Hosted renewal and operational release gates remain open.
