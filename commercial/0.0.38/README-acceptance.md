# Commercial 0.0.35 — restricted sandbox acceptance runner

The runner exercises the existing Stripe read-only adapter, Checkout verification, temporary invitation registry, original activation client, Ed25519 verification and protected loopback download, then revokes the temporary invitation and verifies HTTP 401 without another Stripe lookup. It pins the original archive digest before network access. It generates an ephemeral signing key, never writes to the production registry, and deletes its private temporary directory on ordinary completion or exceptions. A crash can leave temporary files; use a trusted private host and clean its temporary storage. This is a diagnostic, not a deployment or an actual customer delivery.

## Run on an authorized operator machine

Install the pinned requirements in a virtual environment. Supply a restricted sandbox key with read permissions for Checkout sessions and line items, subscriptions, invoices, invoice payments, PaymentIntents and charges via your local secret manager as `AEVRIX_STRIPE_TEST_KEY`. Do not send keys in chat, commit them, or put them in command-line arguments. No live or unrestricted key accepted by the runner. Independently verify that the selected sandbox session, customer and subscription belong to the intended test; the session identifier is not authentication. Use the API version supported by your account and matching the existing adapter contract. Example placeholders only:

```sh
python -m server.acceptance --session cs_test_REPLACE --customer cus_REPLACE \
  --subscription sub_REPLACE --price price_REPLACE --product prod_REPLACE \
  --stripe-version 2026-09-30.preview --archive professional-original.zip
```

Requires an existing paid sandbox Checkout session, exact USD 19 single monthly item, current active subscription and latest invoice matching the Checkout invoice, full captured payment with no refund/dispute. No Stripe writes, no new payment, no production key, no persistent invitation. If a subscription has renewed since Checkout, the strict initial-invoice gate may refuse it. Do not bypass the check. A successful report has schema `aevrix.acceptance.v1`, `status: ok`, `transport: stripe_https_get`, six named checks, archive digest and GET count. It contains no secret, customer ID, license or invitation. Failure exits 3 with a generic `not_passed` report. Never treat a report marked `injected_test` as authenticated Stripe acceptance. Loopback HTTP is intentional for the diagnostic; no external TLS server is started. The prior local HTTPS client/gateway tests remain separate.

## Release gates

The current environment has neither the restricted Stripe credential nor DNS resolution to api.stripe.com. Six new tests use injected synthetic GET responses; no authenticated Python Stripe acceptance has occurred. Existing read-only connector evidence is separate. Local tests are not proof of Stripe API permissions, supported version, current subscription validity or external deployment. No real transaction or fees. Before enabling public HTTPS, confirm ingress validation, durable storage and billing safeguards; before publishing the MCP core, authorize redistribution licensing and validate the exact repacked artifact with the official SDK and Registry publisher. See previous guides. No new public deployment or licensing change.
