# AEVRIX Professional: production cutover record

Decision at 2026-11-30 05:02 UTC: **NO-GO for accepting payments**. The owner requested Live; this records technical readiness, not an additional approval requirement for ordinary reversible work.

## Independently verified

- Taskora Stripe Live serves the Aevrix Professional catalogue. The default recurring price is active at USD 19.00/month. The product is inactive. The Live webhook endpoint list was empty; no active AEVRIX payment link was found. No changes were made to Stripe or to tax settings.
- Render Tiktak888 has the official static site, the existing private Sandbox service and Sandbox public edge, and a separate Sandbox validation service. No AEVRIX production gateway was identified. The two latest Sandbox deployments are running; this is provider deployment status, not approval of Live. The private deploy stages the Google sign-in capsule, not an enabled public login.
- [Hosted Sandbox proof](https://github.com/mmxb88/Aeverix/commit/72783ead8dd597c64fbe0482e82b8a6829928057): initial USD 19 Sandbox payment, signed webhook and duplicate receipt, private issuance and download independently observed. This does not prove a Live customer purchase. No real charge used for testing.
- Google Sandbox source `85e45178af54f63286f9257bdd267b15d7f3cc9b`: existing log verified, 411 tests passed; SHA-256 `5e3dd3d651db12ceb94c7e7e7600a21cc1a13deb3da13cc4faca15fceb0e5916`. This is not a test run on PR #24's current head `e7fac38e5c2dec5755e11d4963548e23df00d4f8` and not the production release gate.

## Cutover order

1. Pin the intended release and prove the actual Render candidate with Checkout disabled: public HTTPS entrypoint, authenticated private gateway, distinct Live identities, restricted credentials, signing key, price allowlist and persistent state; no Sandbox credentials or state copied. Do not provision billable resources under the present authorization.
2. Exercise the release's identity, acceptance, renewal, revocation, download and backup/restore in an isolated rehearsal. Preserve a hashed test log from the exact candidate. Google hosted sign-in still needs its end-to-end test if selected for customer identity.
3. When the separate production endpoint is independently confirmed and safe, configure the scoped Taskora Live webhook with its own signing secret, keep Checkout closed, and verify delivery and fail-closed behavior without creating or charging a real subscription. Confirm merchant/tax geography before opening without changing tax settings prematurely.
4. Only after these gates: enable the product and the authenticated 19 USD/month Checkout; monitor the first actual customer purchase without initiating one. If the gateway or fulfillment is unhealthy, disable new Checkout first, keep the webhook, receipts and existing licences available, and reconcile paid subscriptions. Do not delete state.

References: [Stripe go-live checklist](https://docs.stripe.com/get-started/checklist/go-live), [Stripe subscription events](https://docs.stripe.com/billing/subscriptions/webhooks), [Render private services](https://render.com/docs/private-services), [Render persistent disks](https://render.com/docs/disks), [Revenu Québec small suppliers](https://www.revenuquebec.ca/en/businesses/consumption-taxes/gsthst-and-qst/registering-for-the-gst-and-qst/small-suppliers/).
