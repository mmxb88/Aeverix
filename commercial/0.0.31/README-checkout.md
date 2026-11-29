# Commercial 0.0.31 — operator-controlled Checkout fulfillment (sandbox only)

This private milestone adds a read-only fulfillment command for a completed Stripe Checkout subscription. It is not a public checkout endpoint, a new MCP core version, or a production payment service.

## Operator flow

Use a private administrator directory and initialized invitation database as described in `README-commercial.md`. Independently authenticate the customer and confirm their ownership of the Stripe customer and subscription before operating this command. A Checkout session ID alone is not an authentication credential. Obtain the existing session, customer and subscription identifiers from the trusted Stripe sandbox dashboard. Provision a restricted test key through a secure environment mechanism (`AEVRIX_STRIPE_TEST_KEY`) with read permission for Checkout sessions/line items, subscriptions, invoices, invoice payments, PaymentIntents and charges. Never put a secret key in command-line arguments or logs.

```sh
python -m server.checkout --db private/invitations.db \
  --session cs_test_REPLACE --customer cus_REPLACE --subscription sub_REPLACE \
  --price price_REPLACE --product prod_REPLACE \
  --stripe-version 2026-09-30.preview --output private/invitation.txt
```

The operator must verify the selected API version in the actual account. The command requires a complete, paid sandbox subscription Checkout, one exact USD 19 monthly line, no discounts, tax or shipping, matching customer/subscription, and a fresh complete subscription/invoice/payment/captured-card proof from the existing strict Stripe adapter. The invoice from Checkout must still be the current paid invoice; old sessions after renewal are intentionally not accepted for initial onboarding. It creates a new hashed invitation only after validation; duplicate customers/subscriptions (including revoked records) are rejected by the transactional registry. Retries do not recover the original token; an administrator must reconcile and rotate if the output file is lost. No new charge, webhook, Stripe mutation, public callback or remote account authentication. The cumulative 10-second lookup budget is cooperative, not a hard socket deadline.

Start the loopback beta using `server.run`, provision trust separately, activate using the original client, and download the original archive through the existing protected endpoint. Subsequent activation/downloads recheck Stripe payment evidence, independent of Checkout. No instant offline revocation. A refund racing with the final evidence read may not be reflected until the next request. Do not expose the loopback service to the Internet.

## Evidence and remaining gates

In the AEVRIX Test account, the connector independently observed one completed, paid USD 19 subscription Checkout with a single matching monthly price; its invoice payment was paid, PaymentIntent succeeded, and associated charge was fully captured, with zero refund and no dispute. No Stripe write occurred. Local tests use synthetic fixtures; the restricted-key Python HTTPS transport has not been authenticated against Stripe in this environment. No new Checkout session was created, no real customer invitation was generated, and no real Stripe-to-license acceptance is claimed. Before launch: run the command against a real sandbox session with restricted credentials in a trusted environment, verify authenticated client ownership, implement production HTTPS and abuse controls, review licensing and tax obligations, and test renewals and webhook/reconciliation operations.

Run `python -m unittest -v` from this directory. 80 methods passed on Python with cryptography 46.0.4; 9 new methods include a real loopback activation/download using synthetic Stripe responses and refund refusal.
