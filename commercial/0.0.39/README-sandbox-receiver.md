# Private Render receiver (Sandbox rehearsal only)

This foreground operator runner requires the exact existing private Render
Sandbox, a verified persistent /var/data mount and explicit process opt-in.
It never creates state, touches the older rehearsal directory, calls Stripe,
or starts a public listener. It binds port 10041 to the isolated instance IPv4,
only while a previously approved single-session grant remains active, for up
to five minutes. Do not keep it running as a Render start command. No
automatic restart is intended. A separate external operator must approve and
bind the Checkout before starting it.

Prepare /var/data/aevrix-bound-checkout-v1 as an owner-only root with distinct,
existing audited acceptance state (binding, Inbox, invitations, audit key,
separate checkpoint directory and independently approved buyer metadata).
Use a private certificate and key with the exact private hostname as SAN;
write the certificate's SHA-256 DER fingerprint to certificate.sha256.
Put only the relay token digest and the bound session with start and end
seconds in permit.json. Keep every file owner-only. Do not put secrets in
shell arguments, code, logs, the build environment, or a review artifact.

Using a trusted private interactive shell, set the nonsecret process opt-in
AEVRIX_BOUND_SANDBOX=1, then run
`python -B -m server.sandbox_receiver --allow-exact-sandbox-receipt`.
The independently approved buyer credential and the exact Sandbox destination
signing secret are read without echo. No credential is accepted by the
command line. The public relay must have only the dedicated endpoint signing
secret, that temporary relay grant, and public certificate trust material,
not the buyer credential, a customer session, a Stripe API key or access to
files. The public relay still requires its separately proven ingress boundary.

Startup validates existing paths, actual service type, session binding,
certificate, and grant. A verified request records the minimal receipt in the
same private SQLite accessible to the operator. Receipt alone cannot issue a
license. In local fixture TLS, repeating the same signed request yields one
row. This command was not operated on an actual Render receipt; deployment
and a new Stripe Sandbox transaction are separate verifications.
