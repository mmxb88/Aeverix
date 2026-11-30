# Hosted webhook intake rehearsal

Date: 2026-11-30. This is synthetic and does not activate the Live account.

Two byte-checked application modules from baseline
`94780f47d313821af5728e03a13c5b2a44ca501d` ran on the existing Render private
service, inside an owner-only temporary directory. Hosted startup verified
SHA-256 `1250e01422cce05bbaaac4f5e6e691b07469e41926aa4ad5a3c8d2c65ab60455` of the
ordered JSON map containing just the exact two source texts. The individual
source digests were:

- `server/live_webhooks.py`: `60b82c43219654821d6406f8d0518c7796e14e72b9b7808ad8ea5fcc5782b0e2`
- `server/live_webhook_http.py`: `2927fe0fd2e8a5882bc35ce8ef241fbac1aa290c568bd14f347eca352fa273b4`

The already-deployed Sandbox snapshot does not contain these modules and an
isolated Git fetch on Render required authentication. The two exact module
texts were transferred into an isolated test process, not written to the
deployed source tree. The process ran on a dynamically bound private port with
an ephemeral certificate, and the real public-edge instance's Shell submitted
one synthetic invoice. The HTTP harness and caller were deliberately minimal:
this was not the installed public edge adapter, production listener, public
ingress or a call to Stripe.

| Probe | Observed |
| --- | --- |
| Same invoice signed with the separate Sandbox fixture secret | 400 |
| Invoice signed with the Live-format fixture secret | 204 |
| Same event retried after reopening the SQLite inbox | 204 |
| Rows in the temporary database | Exactly one invoice receipt |
| Temporary directory cleanup after normal process exit | Confirmed |

Observed output (sanitized):

    AEVRIX_INBOX_EDGE 400
    AEVRIX_INBOX_EDGE 204
    AEVRIX_INBOX_EDGE 204
    AEVRIX_INBOX_EDGE_COMPLETE
    AEVRIX_INBOX_RESULT source_sha256_ok=1 statuses=400,204,204 reopened=1 rows=1
    AEVRIX_INBOX_CLEANUP 1

No persistent volume changes, existing-service restarts, configuration changes,
Stripe requests or payments. No real customer data or secrets used. This
proves hosted intake and deduplication only; it is separate from
[the local licence/download rehearsal](PROOF-RELAY-DELIVERY.md) and
[the hosted private TLS transport rehearsal](PROOF-RENDER-PRIVATE-TLS.md).
Still required: mount and verify the actual edge adapter and hosted licence flow,
commission the production signing secret, and verify a real provider delivery
before enabling Checkout.
