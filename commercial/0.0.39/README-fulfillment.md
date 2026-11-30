# Retryable Sandbox Checkout fulfillment — candidate

Scope: initial invitations only. This trusted internal API connects the signed webhook inbox to the existing Checkout/Stripe read-only validation and audited SQLite registry. No listener, scheduling, customer account system, public token delivery or live mode. Do not expose either function to untrusted clients.

## Contract

1. A trusted operator independently verifies ownership of the customer/subscription and the matching Checkout session, then calls `prepare(path, session, customer, subscription)` once. It creates an exclusive private plan file with a freshly generated 256-bit random bearer token. Keep it on durable owner-only storage (POSIX file mode 0600); on Windows enforce private ACLs. Protect this file as a credential and do not log, commit or disclose it. The trusted plan is the approval boundary; its existence does not independently establish ownership. Ensure the file and its directory entry are durably persisted before processing; the existing write_new helper fsyncs the file, not the parent directory.
2. The authenticated webhook inbox must contain the corresponding checkout.session.completed receipt. The inbox is a trigger, not an entitlement or integrity authority.
3. A trusted worker calls `process(inbox, store, plan_path, get, price, product)` using the same private plan, schema-v2 audited registry opened against a trusted checkpoint, restricted Sandbox GET adapter and independently configured price/product. The existing checkout.fulfill validates Checkout and current paid invoice, product, customer/subscription, card charge and refund/dispute conditions. No write to Stripe.
4. On successful proof, a single SQLite BEGIN IMMEDIATE transaction inserts the invitation digest and authenticated invite record. The plan's existing token is used so a retry after an ambiguous commit can recognize the same unchanged active invitation. Returns only issued or already_issued. Revalidates payment on every retry. Different tokens, conflicting identities, revoked/rotated/expired records are denied; no extension or automatic resurrection. A database or audit failure rolls back the new issuance. Initial TTL is fixed at 24 hours. No new schema or changes to existing source files.
5. Secure delivery of the token to the independently verified owner is separate and not implemented. A retry confirming issuance is not a proof of completed delivery. A trusted private plan file may contain the bearer token in plaintext, so access control, encryption at rest where appropriate, retention and independent durable backup are required. Never regenerate a plan as a routine retry. Lost token needs explicit reconciliation or operator rotation.

The transaction prevents duplicate invitations for the same customer/subscription; it is not an exactly-once external delivery guarantee. The inbox does not yet track work status or have a lease/retry scheduler. The new adapter deliberately uses the registry's internal transaction and audit interfaces; future changes to those interfaces require regression tests. A fresh independent checkpoint and protection of private database/plan files remain operational requirements. As with the existing gateway, payment state can change after a read; every actual licence issue/download still requires current Stripe evidence. No automatic rotation from invoice.paid.

## Validation

Local Linux isolated source subset, Python 3.13 with cryptography 46.0.4. Ran `python -m unittest -v test_webhooks test_fulfillment`: 21 tests, 0.300 s, OK, no skips. Eleven new tests plus ten original webhook tests. No network/real keys or charges. Actual original Checkout, Stripe adapter, audit and registry code; existing sanitized Sandbox replay fixture served via injected GET transport. Twelve concurrent attempts yielded one issued, eleven already_issued, one registry row and one audit record. Additional cases: missing signed receipt, owner mismatch, unpaid/refunded evidence, retry after reopening, different plan, rotated/revoked/expired invitations, transport and audit failure, private permissions/checkpoint requirement. No full baseline run in this step.

Verified local Git blob hashes of dependencies:
- license_guard.py 00a6f1cb6647412e42cb6ed48d4591d2a9f0549d
- server/audit.py 7c7ea61e1b8b211cf340732a4ff6c3c0159ff46c
- server/invitations.py b04e7e57e7d2d7bd3ed42332c2cf9ff5da5276ac
- server/beta.py c372f26012f384a64222d09538b23b02081e62ad
- server/checkout.py 24fd493583a595873e517eb925d2db6ea3b75847
- server/stripe_lookup.py 9fb73d839628b8db039e2d16584b233b9d91fc50
- server/audit_ops.py 81a6a541494b815403c1d8efe0c335dba0126107
- server/admin.py 9a2ae1945986f46058541883d2504b6ded64e0f8
- server/webhooks.py 379141626c83f536fbf90c0c596722c2a6d17239
- test_webhooks.py 08c64243b6abada90de6946daf731fadae9f998e
- fixtures/stripe-sandbox-replay.json d31979301a4e1595d13d206100307e74f057dfa7

New tested source blobs:
- server/fulfillment.py e035e79a5b8db5cf65c3e918de785e24c0633eca
- test_fulfillment.py 588fb8e39c2c8eab963cea05c89867026cf758d0

Expected full suite 193 (172 parent + 10 webhook + 11 fulfillment), not fully rerun. Next: authenticated bounded HTTPS intake, durable verified ownership and delivery mechanism, supervised worker, then end-to-end hosted Sandbox. Live handling requires separate reviewed policy and authorization.
