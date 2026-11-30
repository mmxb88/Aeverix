# Stripe Live restricted-key verification, no customer objects

Run `python -B -m server.live_key_probe` only in the isolated production
read-probe mode (`AEVRIX_PRIVATE_MODE=live-read-probe`) of the pinned private
Render service. Never attach the Live secret group to the running Sandbox
release. Preserve its config, deployment reference and state before the
isolated rehearsal. The probe refuses other service types and mixed
Sandbox/Live, Google or extra Live credentials before making any request.

The exact six HTTPS list operations use a fixed creation window (one second
after the Unix epoch) with a limit of one. The probe expects an empty list
from each route, exports no bodies, does not refer to a customer or invoice,
follows no redirects and makes no Stripe writes. It prints only route
statuses. This checks read authorization for list routes; it does not
certify write denial, the Stripe account identity on its own, or issuance,
line-item retrieval, renewal, webhook or payment readiness. Record visible
read-only permissions and account identity separately in the dashboard.

Provider verification: the existing **Taskora Live Stripe connector**
confirmed that all six operations accept the fixed filters and return the
expected empty list object. This did not use the new credential saved in
Render, so its authorization remains unverified until the command runs
in the isolated hosted process. No customer objects were returned; no
charges, invoices, refunds or subscriptions were created or changed.

Linux test evidence: 456/456 in 54.606 seconds, including four new probe
cases. SHA-256 of suite log:
`185d92b20081538efcb9668fc8857e77ae86c6e57c303135fcfe18f023dbdeab`.
