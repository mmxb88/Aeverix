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

## Follow-up: synthetic restore drill (2026-11-30)

- Two new tests passed in the isolated cloud checkout. Four SQLite databases were backed up using the SQLite backup API without concurrent writes. The restored gateway uses the real identity-to-buyer binding and served a pinned archive over loopback TLS before revocation. After restoring the current checkpoint, the receipt remained deduplicated and both download and licence issuance refused the revoked subscription. The restore verifier refused the old generation and a modified file before reopening.
- The broader candidate suite ran **413 tests in 42.471 s, all passed** (log SHA-256 `c9f323a2bee080464c630448581fda0ac505ee950906331bc1017094f6797202`). Test SHA-256 `4d0b9929661abd89402fdba15004aa75e88c045b9a9005b8b3baacc0acbe4c63`. Seven direct fixtures and runtime sources independently match the review branch. This is not a hosted restore, encrypted production backup or automatic checkpoint service. Stripe calls were mocked. No service changes or payment actions.
- Render Tiktak888 exposed no separate Postgres or Key Value instance. The sole AEVRIX disk identified belongs to the private Sandbox and remains unchanged. The existing public preflight is a free service without a persistent disk. A separate small Render web service with a 1 GB disk is quoted at approximately USD 7.25/month before taxes or overages; this is a baseline estimate, not an authorized order. Do not repurpose Sandbox credentials or data. The first production deployment must keep Checkout closed.

## Same-disk plan accepted and disarmed check verified

- Reuse the existing Render service and persistent disk, not a second paid service. Separate the runtime from Sandbox secrets and stop the old test workload before running the commercial workload. A separate folder alone does not isolate processes running with the same system identity.
- Two Sandbox SQLite databases are now encrypted, saved separately, and restored outside Render with verified integrity. This is not a full service/configuration backup. Keep the former deployment and all original Sandbox files in place until operational rollback and separate recovery-key custody are confirmed.
- The readback-verified preflight `aevrix_render_disarmed.py` (SHA-256 `31c15115525cd815331fc1c2e3dae23d7e480221a5a7b36473d14fa252fa3b56`) passed four local tests. It also ran in the actual private Render shell, with an explicit allowlist of platform environment variables only. It wrote, flushed, read, and removed one temporary probe on the existing persistent disk. It refused a synthetic Sandbox variable. The new production directory was empty after the check.
- No service cutover or standing listener, no Stripe operations, no change to the running Sandbox. This is a preflight for the production directory, not a deployed payment gateway.

### Private HTTPS smoke test

The exact smoke fixture (SHA-256 `5cec09fead3dfb758feea3e392de1f4675dfcf186a78448651fa79db85224cd8`) ran in the private Render service shell with only platform variables. Six checks passed over a real loopback TLS connection: pinned certificate and health OK, Checkout, Live webhook, licence and download unavailable, and an untrusted certificate rejected. The temporary key and listener retired after the test. Zero calls to Stripe. No production edge or service cutover tested in this run.

### Public HTTPS to private Render rehearsal — 30 November

- Four isolated test groups passed (log SHA-256 `ff1c550d876c29f3932e427790f001da061a95a2c196f7b1539fdfb623428675`). The temporary edge route verifies TLS against a single pinned, ephemeral private certificate with exact hostname checks; no customer data, keys from Stripe, billing calls, or public app callbacks were involved.
- Hosted candidate `bf0d2ddd16d0314bcc0225a3d8075ab53d7395cc`, with exact edge module SHA-256 `21f00ae76833a7d31441b842f9516320ecc48fec29d91e342bd895445298e4eb`. A request to the actual public HTTPS URL through the existing edge returned HTTP 200 and the expected response from the private service. Live Checkout and Live webhook each returned 404. The pre-existing Sandbox Stripe path remained disarmed at 503. The private deployment was unchanged.
- Existing platforms and same disk only; final sales remain closed. Private listener stopped and verified absent. The exact old start command was restored before redeploying the standard Sandbox route adapter. This verifies connectivity, not commercial payments, launch eligibility, hosted Google sign-in or licence delivery in production.

### Browser identity to signed licence, preview only

Two new integration tests passed in isolated HTTPS with a signed mock identity provider and mocked Stripe reads. The composed app accepts the exact form-POST identity callback, restricts browser licence issuance to the configured origin, and revalidates the same server-side identity against the buyer directory before returning a signed licence or the pinned ZIP. Repeated issuance returned one committed record. Logout, disabled identity and untrusted-origin requests did not authorize download or issuance. No Checkout-creation or webhook route is mounted by this preview. The broader local suite ran **419/419** in 44.270 s, log SHA-256 `c130e3394a9e0d4b2363d8fc0506ad9b3da9515f4d844cb7e6024445ce4422e6`. Seven relevant dependency files and both new blobs were checked against GitHub.

This is not hosted Google sign-in, actual Live Stripe or a self-service launch. The buyer directory presently requires prior verified enrollment. The current USD 19 Checkout entitlement check assumes zero tax, discounts and shipping; do not allow a paid transaction that the verifier would subsequently reject. Confirm supported sales scope and verify the payment policy before opening Checkout.

### Verify commercial amounts without setting tax policy

Now tested in the private review candidate: an explicitly exclusive Stripe price with a completed automatic tax calculation; checkout base and tax totals must match its one item; invoice base and taxes must match its line; paid and captured amounts must then agree across the invoice, invoice payment, payment intent and charge. Unverified tax, inclusive tax, discounts, fees, mismatches, refunds or disputes do not produce a licence. The existing no-tax USD 19 path remains, including Sandbox. Tests use synthetic provider objects. They do not establish actual tax obligations or verify a real taxed Checkout.

Taskora Live was inspected read-only: the current recurring USD 19 price still returns `tax_behavior=unspecified`, so this does not prove that a taxed purchase on that price could be fulfilled. No tax or payment settings changed. Do not open Checkout until the accepted configuration and sales scope are verified. Official references: [Stripe Checkout line item amounts](https://docs.stripe.com/api/checkout/sessions/line_items), [Stripe invoice amounts](https://docs.stripe.com/api/invoices/object), [Stripe line taxes](https://docs.stripe.com/api/invoice-line-item/object?query=taxes).

The complete local candidate suite ran **421/421** in 46.132 s. Log SHA-256 `98afbb3cd15e97ad25ca47ebcc75151d863346c5a7fd2ad7f3a77614623eaf47`. Four changed/test files were read back from GitHub. First-sale validation and routing of a later paid renewal to the original buyer and same subscription still require separate acceptance. No deployment or payment initiated.

### Renewal invoice bound to the established buyer — no live release yet

The previous browser integration refused a legitimate second paid invoice after binding to the initial Checkout. A loopback HTTPS test now proves that the same verified customer and subscription can obtain a renewed signed licence after the current paid invoice and matching signed receipt, with one committed record per invoice, a pinned download, and denial after revocation. No receipt, wrong customer and old token were refused. No extra charge was initiated; IdP and Stripe evidence were synthetic and SQLite, TLS and licence signatures were real.

Full isolated suite: **422/422 passed**, 45.863 s; log SHA-256 `272ce0d2ab66c232dc915d151e7307b4a4fa0c2e318c26569ce57a063564d88a`. Runtime and test blobs read back on private review branch at `e642e015312159dce68fdeec38e3bc66bbd6a3a9`.

Keep sales closed. In-cycle reissue of an expired 24-hour licence during the same paid month is not implemented by this change. Hosted Google sign-in and the real production billing configuration remain unverified.

### In-cycle licence refresh now verified locally

After deliberate 24-hour expiration on an active paid month, the authenticated issuance endpoint can rotate the signed licence in the **same invoice record**, after fresh payment evidence and the original signed receipt. Old licence and download paths never trigger a refresh; the prior token remains expired, and a stable retry returns the replacement. Refunded, revoked and corrupted states remain denied. The replacement is still limited to 24 hours and to the paid interval. Both new tests passed on real loopback HTTPS with synthetic provider data; no Stripe charges or production deploy. Full local suite **424/424 passed** in 46.484 s; log SHA-256 `62f13a95f687ce4a6d683b86fa52285b749ef217a871c5adebd1f7a663807f84`. Runtime and test matched GitHub review commit `55b25eb3a11072b0636af629b7acd79bff314edc`. Hosted, real Google sign-in and Live configuration gates are still open; do not open sales.

### Hosted Google Sandbox identity — actual account consent

Render private egress reached the Google OpenID discovery document and key set over HTTPS. The public temporary identity-only route returned 303 to the exact Google domain with form POST, PKCE S256 and the configured HTTPS callback. An anonymous session request was refused (401), Live webhook 404 and Sandbox webhook remained disarmed (503). The owner approved Google consent through the browser handoff. The returned browser landed on the exact AEVRIX `/v1/signin/session` route, with no visible browser error. The callback code only returns that redirect after verifying the Google token and issuing an opaque session. We did not independently capture the final page's HTTP status, inspect account data, or log credentials. No Live Google credential, Stripe API call, licence, payment, or persistent customer data was used in this identity-only test.

The first temporary edge deploy lacked `cryptography`; the separately reviewed retry used the pinned existing dependency. The original build/start settings were restored, the temporary grant removed, and the private listener stopped after the test. Only the existing Render services were used. This is not a production cutover; verify Stripe Live configuration, production binding and sales policy before opening checkout.

### Taskora Live provider audit, read only

Provider readback at 05:58 UTC: card payments, charges and payouts enabled, no requirements due in the account response. AEVRIX product is inactive; its default USD 19 monthly price is active. No Live webhook endpoints are registered. AEVRIX has no product-specific tax code. Stripe Tax settings are active with Canadian federal and Quebec provincial registrations shown as active in Stripe. This is not independent confirmation of government registrations. The default product tax code is General - Electronically Supplied Services. Whether that category is suitable for the downloadable Professional edition and the actual launch audience remains to be confirmed; do not change it or the account-wide defaults from this audit.

The price itself has `tax_behavior=unspecified`. The account default is `inferred_by_currency`; [Stripe documents](https://docs.stripe.com/tax/products-prices-tax-codes-tax-behavior#set-a-default-tax-behavior) that this is exclusive for USD and CAD. The tested taxed-payment verifier currently requires the *price object itself* to be explicitly exclusive. Do not assume the fallback works in this code. Before opening sales, verify a matched Sandbox fixture with this exact shape and select a reviewed implementation or defined price; verify the exact product tax treatment and supported launch audience. The [Stripe webhook destination](https://docs.stripe.com/webhooks) still needs a validated production handler, separate signing secret and event allowlist. No tax calculation was run in Live mode. No settings, products, webhook, payments or fees were modified.

### Launch audience and inherited USD billing behavior

The owner selected both businesses and individuals. This does not select sales territories, choose a tax classification, or authorize a Stripe settings change. A review candidate now also accepts the existing `unspecified` USD price when authenticated Stripe evidence shows a completed automatic calculation and an exactly reconciled subtotal, separately added tax and paid/captured amount. Invoice tax must still be explicitly exclusive and match the single invoice line. Inclusive, inconsistent, unconfirmed or unsupported currency evidence is rejected; the test is not a tax calculator or a claim of exemption. No provider settings changed.

Two new tests plus the existing amount-verification tests passed; full local suite **426/426** in 45.588 s, log SHA-256 `cfbb4171be3ad239f2775742675ec26145ddc1be5a67cb242f9972b80fecebc0`. Private GitHub code/test readback `3e5716fe672f504ecf14b68d0f8f9da27f98eada`. Still validate a real Sandbox Checkout and resulting invoice with tax using business and individual fixtures, and the chosen tax treatment and scope. No charge, tax setting, hosted app or Live Checkout changed.

### Actual Stripe Sandbox invoice preview — tax configuration blocker

Read back the active Sandbox recurring USD 19 price and confirmed `livemode=false`, Stripe Tax setup pending, and no active Sandbox registrations. With a synthetic Quebec billing location, Provider Invoice Preview with automatic tax enabled rejected the request: a valid Sandbox head office is required. Offset/control preview from the same Sandbox with automatic tax disabled returned a draft preview only: subtotal 1900, total and due 1900 USD, no tax lines. No invoice was finalized, no customer or subscription created, no charge, and no account setting changed. [Stripe documents invoice previews](https://docs.stripe.com/api/invoices/create_preview).

Before claiming a taxed business or private-customer result, configure an authorized fictitious Sandbox tax location and registrations, then compare provider response for both test personas on the exact corresponding USD price. Real Tax settings, registration, product, and prices stay untouched.

### Stripe Tax Sandbox invoice previews (2026-11-30)

After owner approval, configured a fictional Montréal head office and two test-only registrations (Canadian federal and Québec) in the dedicated AEVRIX Test sandbox. The API returned settings `active`, two registrations `active` and `livemode=false`. The default product tax code and price were unchanged. Taskora Live was not modified.

| Preview | Customer input | Base | Exclusive tax | Total |
| --- | --- | ---: | ---: | ---: |
| `upcoming_in_1UhNnxCVQhFIRU99s3j5pJQG` | Québec individual; no tax IDs | USD 19.00 | USD 0.95 + 1.90 | USD 21.85 |
| `upcoming_in_1UhNnyCVQhFIRU99EJuA0udG` | Québec business scenario; two example tax IDs from Stripe documentation; no exemption requested | USD 19.00 | USD 0.95 + 1.90 | USD 21.85 |

Both requests used the same existing Sandbox price. Stripe returned `automatic_tax.status=complete`, two `standard_rated` exclusive taxes on the USD 19.00 line and a USD 21.85 draft total. The business preview echoed both tax ID types. These were invoice previews, not finalized invoices, subscriptions created by this test, payments, or hosted Checkout tests. The result does not establish registration, exemption, or classification obligations for the actual business and does not authorize any production tax changes. Hosted Checkout remains to be tested with the agreed launch tax configuration.

### Worldwide sales scope and market gates (2026-11-30)

Owner selected worldwide distribution, for businesses and consumers. This sets the target scope, not a production eligibility list. Maintain a positive eligibility matrix by billing jurisdiction and buyer type; distinguish confirmed taxable treatment, validated no-collection treatment, pending review, and prohibited. Do not treat a successful zero-tax Stripe calculation, a selected country, a payment card origin, or a self-declared business name as a tax/compliance decision. Where jurisdiction or buyer type cannot be established before payment using the supported flow, keep Checkout closed for that combination. Reconcile the provider-confirmed billing jurisdiction, tax state and amounts before delivery. Do not rely on blocking only after a payment has been captured. This is a rollout plan, not an implemented production control.

Additional test-mode recurring previews, with existing Canadian federal and Québec test registrations only (no setting changes):

| Test location | Total USD | Stripe taxability reason | Preview |
| --- | ---: | --- | --- |
| ON | 21.47 | `standard_rated` | `upcoming_in_1UhNrMCVQhFIRU99iKyMCFyF` |
| FR | 19.00 | `not_collecting` | `upcoming_in_1UhNrKCVQhFIRU99InJmndKX` |
| GB | 19.00 | `not_collecting` | `upcoming_in_1UhNrLCVQhFIRU99vIgRrPZS` |
| NY | 19.00 | `not_collecting` | `upcoming_in_1UhNrLCVQhFIRU99QLHEATcB` |

All four returned `livemode=false`, draft status, a USD 19.00 subtotal, and `automatic_tax.status=complete`. In France, the UK and New York, `not_collecting` was observed, not a finding of exemption or local eligibility. No payments, filings, registrations or live writes were made in this pass.

| Market group | Launch review required |
| --- | --- |
| Canada | Verify actual merchant registrations and software/subscription classification, including provincially administered taxes where relevant. Canada export treatment may depend on licensing terms and customer circumstances: [CRA](https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/4-5-3/exports-services-intangible-personal-property.html). |
| United States | Review state-level nexus, local product treatment and Stripe Tax coverage; the New York preview is not a nationwide result. |
| European Union | Review customer type and possible non-Union OSS treatment for consumer sales: [European Commission](https://taxation-customs.ec.europa.eu/taxation/vat/vat-directive/place-taxation_en). |
| United Kingdom | Review separate UK treatment, customer status and location evidence: [HMRC](https://www.gov.uk/guidance/the-vat-rules-if-you-supply-digital-services-to-private-consumers). |
| Other markets | Verify each jurisdiction and tax type; for example, [Australian Taxation Office](https://www.ato.gov.au/businesses-and-organisations/international-tax-for-business/gst-for-non-resident-businesses/gst-on-imported-services-and-digital-products) and [Singapore IRAS](https://www.iras.gov.sg/taxes/goods-services-tax-%28gst%29/gst-and-digital-economy/overseas-businesses). Unreviewed markets remain closed to payment, not assumed tax-free. |
| Restricted markets and counterparties | Exclude cases prohibited by [Stripe](https://stripe.com/legal/restricted-businesses) or the [applicable Canadian rules](https://www.international.gc.ca/world-monde/international_relations-relations_internationales/sanctions/index.aspx?lang=eng). Stripe Tax [coverage](https://docs.stripe.com/tax/supported-countries) is not a payment eligibility list. |


### Checkout tax wiring rehearsal (2026-11-30)

The Sandbox adapter now has an explicit `test_tax_checkout=True` option. The separate `allow_create=True` gate is still required. The rehearsal requests automatic tax, mandatory billing address, and optional business tax ID collection. It refuses to return or recover a handoff unless the test-mode response confirms the flags. The existing Sandbox default and the read-only Live adapter are unchanged. Use a dedicated synthetic customer without a saved shipping address.

The Stripe Checkout schema limits only **shipping** address countries, not billing countries. Requiring a billing address or checking after payment is not a pre-payment market gate. Do not repurpose shipping addresses for this digital product. Rehearse a separately verified market gate before opening a public checkout. [Stripe Checkout parameters](https://docs.stripe.com/api/checkout/sessions/create) · [Tax address precedence](https://docs.stripe.com/tax/checkout/page)

Validation on Python 3.12 with pinned dependencies and mock Stripe transport: 428/428 commercial tests in 48.059 seconds, including 11 adapter tests. Test-log SHA-256: `d1788c9ce12db3a4d657ed311fad05dd73ed2ab5c38e1cf1364e3841ec71b4c7`. No hosted checkout opened or completed in this validation, no payment, no deployment, and no Stripe settings changed.

### Stripe-hosted Sandbox session evidence (2026-11-30)

Created a dedicated synthetic customer in AEVRIX Test with no email, saved shipping address or payment method. Stripe accepted the candidate adapter's Checkout form fields via the connector and an independent GET confirmed the same session: subscription mode, USD 19.00 subtotal, `livemode=false`, `status=open`, `payment_status=unpaid`, full billing collection required, automatic tax enabled with `requires_location_inputs` before buyer input, and optional business tax ID collection enabled. No invoice or subscription was present; no card was entered. The session was set to expire at 2026-11-30T06:52:14.000Z. Provider reference suffix: `NubDY4HhLABq`. This proves API acceptance and readback, not a completed hosted Checkout, deployment of the adapter, or a tax amount for a submitted address.

A separate Sandbox creation request with `approval_method=manual` was rejected by the connector with `INVALID_ARGUMENT`; no session or charge was returned. The preview schema mentions this field but the current public Checkout create reference does not document it. No conclusion about account enrollment or general Stripe feature availability. Do not rely on this for pre-payment enforcement or renewal until independently proven. No Stripe Live changes.

### Alternate pre-payment jurisdiction gate (design only)

Stripe [invoice previews](https://docs.stripe.com/api/invoices/create_preview) have no payable invoice; use them for amounts, not as evidence of buyer location or a collection block. A controlled pilot could use a fresh manually approved `send_invoice` draft each cycle, `auto_advance=false`, no scheduled finalization, and server-side independently verified market/buyer policy. Re-read the candidate draft before explicit finalization and compare the resulting address snapshot, line, amount and tax before sharing any hosted invoice URL. Unknown, stale or mismatched evidence denies creation or access; no direct charge endpoint. This is manual billing, **not** automatic renewal.

The current commercial verifier requires `charge_automatically` and subscription invoice ancestry. This pilot requires a separate payment-proof verifier, duplicate/retry protection, controls for superseded payable invoices and rollback, and a Sandbox rehearsal before use. A non-2xx `invoice.created` webhook only delays automatic finalization and does not enforce a market gate. [Collection methods](https://docs.stripe.com/billing/collection-method) · [Draft invoice](https://docs.stripe.com/api/invoices/create) · [Finalize](https://docs.stripe.com/api/invoices/finalize) · [Webhook timing](https://docs.stripe.com/billing/subscriptions/webhooks). No changes made to billing, Stripe Live or production.

### Actual Sandbox manual invoice draft rehearsal (2026-11-30)

In AEVRIX Test only, a standalone `send_invoice` draft was created with `auto_advance=false`, no scheduled finalization and pending items excluded. Stripe required a valid email, so a dedicated fictional customer used a reserved non-deliverable test address; no email was sent. Stripe rejected the existing recurring price on a standalone invoice item. The accepted line instead used an inline one-time Sandbox price at USD 19.00, explicitly tax-exclusive, on the unchanged Sandbox product. This is not an automatic subscription or a price change in Live.

Independent GET after adding the sole line returned: `livemode=false`, draft, `auto_advance=false`, unscheduled, zero payment attempts, zero paid, no finalization time, no hosted payment URL, no invoice PDF. Synthetic Québec address, `automatic_tax.status=complete`, USD 19.00 subtotal + USD 0.95 and USD 1.90 exclusive taxes = USD 21.85. Fixture invoice reference `in_1UhOC0CVQhFIRU99ohAVu8fQ`. The draft was deliberately not finalized, sent, shared or paid.

The local test wrapper refused nine synthetic negative inputs before making provider writes: `france`, `missing_province`, `ontario`, `wrong_customer`, `live`, `not_fixture`, `unapproved_email`, `registered_payment_method`, `shipping_override`. This was an isolated QA gate for one fixture, not an implemented Live customer eligibility control. Next: prove guarded finalization and secure release of the payable link with isolated data; then build an independent manual-invoice payment verifier before any pilot. Nothing touched Stripe Live, the public site or production.

### Explicit Sandbox draft finalization (2026-11-30)

Re-read the exact synthetic CA-QC draft from the authorized test account. A local, fixture-specific guard required current data (under 10 seconds since retrieval), exact fixture customer/account/invoice, reserved email, no shipping override, one exact line and price, the expected tax result and totals, no previous payment or finalization, and automation disabled. It rejected 14 synthetic variants without calling any Stripe write: `non-QC`, `missing address`, `wrong identity`, `deliverable address`, `mode mismatch`, `wrong context`, `stale`, `replayed open draft`, `automatic advance`, `scheduled`, `already paid`, `wrong total`, `missing tax result`, `extra line`. The guard was used only in the test harness; it is not a deployed, general buyer verification or a concurrency guarantee.

Executed the authorized test-only [Finalize Invoice](https://docs.stripe.com/api/invoices/finalize) once with `auto_advance=false`. Independent invoice and invoice-payments reads confirmed: exact invoice `in_1UhOC0CVQhFIRU99ohAVu8fQ` moved to `open`, finalized at `2026-11-30T06:38:35.000Z`; customer, complete tax result and billing address snapshot were unchanged; USD 21.85 due; zero paid and zero attempts; one unpaid, open Sandbox payment record. A Stripe HTTPS invoice URL exists but was neither opened nor shared. Nothing was sent, charged, automatically renewed, or changed in Live. The real merchant launch remains gated on a production-grade eligibility policy and a standalone invoice-payment verifier; the subscription verifier cannot issue a licence for this standalone invoice.

### Commercial direction and closed deployment candidate

The owner superseded the manual-invoice exploration. Resume AEVRIX Professional as a Stripe subscription at USD 19/month, no standalone invoice work. Keep the old evidence for audit; don't change or reuse test fixtures to sell.

Fresh readback: Taskora Live expanded product/price resolves to the intended USD 19/month active price, but the parent product is inactive and there are no Live webhook endpoints. Render's site and Sandbox services are present; the production receipt/licence gateway is not mounted. It would not be safe to publish a purchase link while payments cannot be reliably connected to signed fulfilment.

Added `server/live_cutover_router.py` as a fail-closed assembly for pre-opening. It composes the browser delivery and Live webhook with one exact HTTPS origin and the same durable inbox, and has no Checkout writer. Checkout returns 503 while login, signed receipts, licence and download can be checked independently. Health indicates process liveness only; it cannot activate sales. The router requires a real trusted ingress and production configuration; no Render deploy or Live write was made.

Linux, Python 3.12, 431/431 local candidate tests in 50.443 s. Three additional loopback TLS tests exercised closed Checkout even when authenticated, correct-origin routing, a synthetic signed event committed once and acknowledged twice, rejection of the Sandbox signature, and verified licence/download using the existing simulated payment fixture. Tests are not a production payment. Log SHA-256 `bde9ab0755c076b7a271947195f3b460a408260f7c3e583ce223f246b014b234`.

Next cutover gate: bind the candidate to Render with separate protected production credentials and verified state, keep Checkout closed, establish and verify the exact Stripe Live webhook endpoint, then verify geography and controls for recurring Checkout before opening. Preserve backups and original Sandbox state. No real test charge.

### Private Render startup assembly and network decision

Added a closed startup composition for the exact existing private Render service and reserved production disk directory. It validates a separate production HTTPS origin, separate Stripe/Google and signing identities, a restricted Live Stripe read credential, and four existing private SQLite stores. Missing/mixed configuration, missing/corrupt state, aliases and symlinks fail before an app is exposed; it never creates databases or contacts Stripe/Google at startup. Checkout remains unavailable. No secrets committed and no real keys tested; the WSGI composition still needs the trusted HTTPS/framing ingress and production credentials. 434/434 Linux Python 3.12 tests in 50.011 seconds; log SHA-256 `92a4dbf462e8607a3f01d7328eefd3ea2e0ed34acb61d7d8bdf71310e937419c`.

The already-paid persistent service is private. [Render does not support changing an existing service's type](https://render.com/changelog/change-your-services-backing-repo-or-image-in-the-render-dashboard). Reuse the disk and private backend. The existing public edge is Free; [Render documents idle spin-down and advises against Free instances for production](https://render.com/docs/free). An always-on Starter upgrade of that existing public edge is listed at [USD 7/month](https://render.com/pricing) before applicable taxes or overages, with no additional disk or second private service. No upgrade without specific owner approval. Preserve and isolate Sandbox, connect production keys, validate exact payload/signature/routes in a real closed deployment, and do not publish a link or charge a payment before those checks. No actual deploy, plan/price change, or Stripe operation.

### Existing paid edge deployed with sales closed

The owner approved the existing public edge compute upgrade at USD 7/month. Render confirms one 0.5c-512mb instance, no new service or disk and no change to the existing private service. The compute upgrade's automatic rollout (`dep-dc6hsdou01pc73cepr60`) succeeded with the former source.

Closed edge source `5a1e482f4d9fb9d5f2314f5202272f37f13f4b35`, pinned source SHA-256 `f20d10a3724a828f452d7bc20f9b11b2046b6d49682b53f48727b41ef3b47171`, two local tests passed. Only the public edge's start command was changed. Exact deployment `dep-dc6hu297lnhs73f7ot7g` reached Live at `2026-11-30T07:01:37.662789Z`. Independent external HTTPS checks: `GET /healthz` returned 200 and exact closed-edge body; Checkout, Live webhook, licence, and Sandbox webhook all returned 503. No Stripe link, credentials, endpoint registration or customer action. No private server or disk change. Render's legacy hostname is being used for staging only until production origin and OAuth separation are confirmed; no DNS change. Next mount the private runtime with separate production credentials and create the scoped Live webhook only after the verified HTTPS route is ready.

### Private TLS relay for Live receipts (candidate)

The review candidate adds a Stripe webhook relay for the exact path, with fixed private destination, pinned certificate and TLS hostname validation, independent relay grant, bounded raw JSON, and strict response handling. The public edge holds no Stripe signing secret. Only the private receiver verifies the original Stripe signature and stores the receipt. No acknowledgement on unreachable storage; a duplicate signed delivery is acknowledged without re-inserting it. External framing and deployment remain separate.

Actual private loopback TLS and SQLite, fully synthetic requests: original bytes survive; changed bytes, wrong relay grant and the Sandbox signature are refused; simulated storage failure is a retriable 503; duplicate deliveries return 204 and leave one receipt. Three new tests, 437/437 total in 50.957 s; log SHA-256 `6703bed03718dabd19d7f66c67bbda678395b5a6859cd23985bae875a885de41`. No actual Stripe or Render changes. Next bind to the existing paid edge and verify with the commercial endpoint still closed. Keep all Live secrets out of edge configuration; the staged public gateway continues to deny every payment and licence route.

### Existing paid address and private configuration checkpoint

Actual read-only Render Shell check on the exact private service: disk mounted and reserved directory private (0700), zero of four production SQLite stores, zero of ten required production configuration entries, two Sandbox variables present. No value was printed. Sandbox remains intact. Do not load production secrets into the currently running Sandbox workload or begin production delivery with uninitialized state.

The candidate can reuse the one exact paid Render HTTPS address, without a domain purchase, only with explicit `AEVRIX_LIVE_REUSE_CLOSED_PAID_EDGE=1`. No other Sandbox-like origin is accepted under that switch. Mixed Sandbox and Live configuration and reuse of the Sandbox Google client remain refused. The expected callback is `https://aevrix-webhook-sandbox-preflight.onrender.com/v1/signin/callback` once the closed production route is configured. No DNS, credentials or settings changed. Local suite 438/438, 50.302 s; log SHA-256 `d6a7cdf757360df17351d363b9877326bc25c86b553a6bee7eb15fd1055cc8f6`.

Next owner-assisted handoff: configure a dedicated restricted Taskora Live **read-only** key and Google production OAuth client through their secure dashboards, after protecting and separating the runtime from Sandbox. Create the separate webhook signing secret only once the exact private receipt path is safely wired and checkout remains closed. No secrets in chat or GitHub, no charge and no additional service.
