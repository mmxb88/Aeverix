# Live payment policy preparation — offline review only

The shared strict entitlement evaluator now receives an explicit boolean internally. The existing public StripeLookup callable still hardcodes false; StripeTestGET still rejects live credentials, and the existing Sandbox signer, license verifier, checkout, webhook and gateway retain their original Sandbox restrictions.

The separate server.live_review.review function accepts a trusted synthetic or offline five-response snapshot (subscription, invoice, invoice payments, payment intent, charge), fixed customer, subscription, price, product and observation time. It evaluates the existing narrow 1900 USD minor-unit single-card policy, requiring all seven existing livemode checks to be exactly true, matching IDs and periods, no refunds, disputes, discounts, taxes or credits, and returns a review status only. No Evidence object, network transport, API credentials, signer, license issuance or deployment is exported by this offline review. The supplied timestamp and snapshot are not authenticated or proven fresh; the function is a diagnostic, never a production entitlement or authorization boundary. Do not expose it to untrusted input. Tests synthesize live flags; no real Live Stripe evidence has been collected.

The narrow untaxed fixture is not a legal production tax decision. Actual Live launch requires a reviewed price/currency/tax policy, restricted mode-bound transport, independently configured live product/price and keys, separate durable state, signing trust, checkpoint and webhook secret, and verified end-to-end production ingress, renewal and recovery. Existing Sandbox must not accept Live data. Do not enable actual charges without explicit owner authorization. Stripe references: https://docs.stripe.com/api/invoices/object and https://docs.stripe.com/api/invoice-line-item/object.

## Actual validation

Python 3.13.5 / cryptography 46.0.4. Eight targeted tests passed in 0.019s. Available combined suite ran with a cleared environment and warnings promoted: 88 tests in 2.824s, OK, exit 0. Log SHA-256 554a83bf19b0ddf902473ef536f53ed9652eab38d7c49cdd983d6a5e8bfcf29d. Tests cover the offline positive case, no input mutation or network opener, every mixed-mode field (including non-boolean values), amount/currency/tax/discount mismatches, refund/dispute/unpaid refusals, identity/period/payment relationship, incomplete snapshot, and public Sandbox transport/signer/verifier refusing Live. No original ZIP or historical 172 tests in available local subset. Expected combined count 260, not yet a full regression. No Render changes, Stripe calls or expenditure.

Exact tested blobs:
- server/stripe_lookup.py: 4ff31614355e03fe6b773868729c824ba580bb7c
- server/live_review.py: e809eb98adf8c95284299fbaae6e959a61733104
- test_live_review.py: ee0b524bcc0dfeec5c5cffbf9fb0e310ce915160
