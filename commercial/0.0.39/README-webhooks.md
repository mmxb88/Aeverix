# Stripe Sandbox webhook intake — candidate

This module accepts authenticated Stripe snapshot event bytes from a future trusted HTTPS ingress. It has no network listener, worker, payment API calls, or licence/credential delivery. Only direct-account Sandbox events are accepted. No live mode or Connect support.

## Contract

- `Inbox.create(path)` explicitly provisions a new database in an owner-only directory; no overwrite. `Inbox(path)` opens existing state.
- `inbox.receive(raw, signature, secret)` checks the untouched bytes, HMAC-SHA-256 v1 signatures, one timestamp within 300 seconds, bounded input size, and strict event context. It queues checkout.session.completed and invoice.paid identifiers. Other authenticated Sandbox event types return ignored.
- A committed row returns queued; already recorded event or (kind, object ID) returns duplicate. Conflicting recorded event ID is refused. SQLite serializes writes, and the unique constraints prevent concurrent duplicate queue entries. Only identifiers, type and received time are stored. No raw event payload, credential, customer email, payment data or invitation is stored.
- Input refusal raises Rejected; database or capacity errors propagate. A future ingress must acknowledge success only after durable commit, reject ambiguous headers/framing and oversized bodies, return generic errors and protect the signing secret. Do not enable the endpoint yet.

## Release boundaries

Queueing is not fulfillment. A future worker must reread current Stripe evidence with the existing strict lookup policy, establish verified account ownership and bind the checkout to the intended customer, atomically reserve/idempotently record issuance, and support retries, recovery and secure credential delivery. Do not create licences solely from signed event content or browser redirects. Refund, dispute and cancellation enforcement remains with fresh server-side evidence at access time; no new event handling for these yet.

The inbox is separate from the audited invitation registry and is not an authenticated journal. Limit is 10,000 rows, no automatic deletion, processing status, durable work lease or retention implementation. Use private persistent storage and backup under operator control. Deduplicated alternate event IDs are not stored as aliases; deduplication is a queue-entry guarantee, not exactly-once fulfillment or immutable event history. Test secret format does not establish which Stripe environment issued the secret; the operator must configure a Sandbox endpoint secret and the code separately denies live-mode event fields. The signing secret must be different from API credentials and signing/audit keys.

References: https://docs.stripe.com/webhooks and https://docs.stripe.com/checkout/fulfillment. No Stripe configuration changed.

## Validation

On the local Linux environment, ran `python -m unittest -v test_webhooks` in an isolated directory containing the two new files: 10 tests, 0.069s, OK, no skips. New Git blob hashes verified against the locally tested bytes:

- server/webhooks.py: 379141626c83f536fbf90c0c596722c2a6d17239
- test_webhooks.py: 08c64243b6abada90de6946daf731fadae9f998e

Previous 172 tests are recorded in the parent branch, not rerun in this environment. Combined suite of 182 expected tests still needs a full checkout and execution. No real Stripe requests, credentials, public deployment or expenditure.
