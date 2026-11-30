# Dedicated Live relay certificate and grant

Generate inside an authorized private operator environment with a 0700 parent.
The named directory must not already exist. For a production issuance, do not
use a path shared with the Sandbox runtime or Git checkout.

    python -B -m server.live_relay_material --new-private-directory /path/to/private/new-relay

The issuer uses a 3072-bit RSA key, an exact internal DNS SAN, TLS server usage,
a 90-day validity period and an independent 256-bit relay grant. It will not
reuse an existing directory. Terminal output contains only the public
metadata. Private key and grant stay in owner-only files and must not be
sent in chat, GitHub, attachments or logs. Test material is disposable.

## Provisioning split

| Material | Private receiver | Public edge |
|---|---|---|
| Certificate PEM | Render secret file name `aevrix-live-relay.pem` | Explicit pinned certificate PEM |
| Private key PEM | Render secret file name `aevrix-live-relay.key` | **Never** |
| Certificate fingerprint | DER digest in `AEVRIX_PRIVATE_TLS_DER_SHA256` | SHA-256 of the exact PEM bytes |
| Random relay grant | `AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT` | Its corresponding dedicated relay-grant setting |
| Taskora Stripe API key or webhook signing secret | Dedicated Live private config only | **Never** |

Use Render's secret-management surfaces. Preserve the existing Sandbox
configuration and leave its process unable to access Live credentials.
Provision the private receiver and verify its authenticated TLS first.
Do not enable a Live sale route while commissioning. For rotation, issue into
a distinct private directory and replace receiver/edge trusts during a
coordinated closed window, never overwrite or revoke the current material
as part of generation. A certificate fingerprint may be shared inside the
private repository; the grant and private key must not.

Local handshake uses the exact name in the new cert and verifies the PEM
pin at the edge and DER pin in the receiver. A wrong hostname, wrong grant
or storage failure must not acknowledge a receipt. The real hosted
installation, key-test and process replacement are separate proof gates.

Linux evidence: 452/452 local tests in 54.816 seconds. Three new tests cover
exclusive generation, safe CLI output, and a real TLS loopback with exact DNS
SAN and grant. Full-suite SHA-256:
`612d9882cc42fdc98478ca3d7efc54d4e6b9e7cdc6296a72d134b4a3327140ea`.
No actual production credential was generated or installed in this rehearsal.
