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


## Separate restricted Live HTTPS diagnostic

Added `server.live_transport` without changing or importing it into the Sandbox runtime. It accepts only an explicitly supplied `rk_live_` credential and pinned API version, uses the fixed HTTPS Stripe origin with no proxy or redirects, allows only five entitlement GET routes and exact queries, bounds responses to 1 MiB and returns redacted transport errors. `review_live` invokes the existing strict policy with `live_mode=True` and returns only a diagnostic status. It is not a licence issuer, Checkout integration or public endpoint. Configure read-only permissions in Stripe; a key prefix does not prove permissions or account ownership. Do not use actual credentials in tests or source. No production activation until tax, account/product/price identity, mode-specific durable state, signer, webhook, client trust and hosted acceptance are reviewed.

Nine new isolated local unit tests passed (0.021s) using mocked HTTP and a mocked evaluator for the binding test. No live or Sandbox network calls. Existing 88 passing tests are prior evidence, not rerun here; expected full suite 269. New tested Git blobs: `6116f360dfccfdef4cc783e4120fb887cfdf4ed4` (transport) and `a77fd094b0547d04fc0d5ea3c97eaafca9e4bf36` (tests). The exact complete checkout still requires regression. No Render service or billing change.


## Live merchant catalog checkpoint — Taskora

The owner explicitly approved Taskora as the Live merchant while retaining AEVRIX Test as a separate Sandbox. Authenticated Stripe Live readback confirmed card payments and payouts enabled, the existing USD 19 monthly recurring licensed price active, and that price attached as the default to the existing Aevrix Professional product. The product remains inactive and unavailable for purchase. Before the catalog update, zero subscriptions were found for the price and none of the three active account payment links referenced it. No payment link, Checkout session, subscription or charge was created. No tax settings were changed; tax behavior remains unspecified by owner request, not a determination of tax obligations. No Render change or additional service purchased. Before enabling customer purchases, validate full regression, separate Live issuance and fulfillment, merchant disclosure, tax treatment, and launch approval. Do not modify other Taskora products or reuse Sandbox keys/state. The 70-file/269-test runtime freeze is unchanged; this is documentation of provider-side catalog changes only.


## Operator-only Live licence candidate

Added `server.live_license` with an independent Ed25519 signature domain and Live-only verifier. The issuer requires a restricted Live Stripe credential and rejects a signing key matching the independently supplied Sandbox public key. The operator must verify that the supplied public key actually belongs to the Sandbox and independently authenticate the customer; the primitives do not provide ownership, durable issuance, revocation state, delivery or customer authorization. Each issuance requests fresh Stripe evidence through the existing five-route HTTPS policy, checks the paid period, refund/dispute status, identities, mode and evidence freshness, and caps token lifetime at 24 hours or the end of the paid period. Offline verification cannot detect refunds until expiry. Existing Sandbox code is unchanged. The narrow untaxed USD 19 policy still refuses taxed invoices; no tax decision or production activation. The original Professional archive and its client do not yet consume Live licences. No public route or actual Stripe call was made.

Local validation: 18/18 tests passed (0.095s), including 9 new licence tests and 9 existing transport tests. Mocked HTTP responses passed through the actual strict evaluator; Ed25519 operations were real, using disposable keys. Five existing dependency/test blobs matched the prior Git tree. Expected combined suite 278, not fully executed. No Render or Stripe changes. Tested new blobs: `c871b10d29f4c582f949bb057af3899126e4a153` and `65271017db316c127118bc866f54e82d6a77b6a5`.
