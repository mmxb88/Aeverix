# Commercial 0.0.39 — fixed release validation and activation gates

### Render Sandbox renewal — authenticated acceptance passed (2026-11-30 UTC)

The existing private Render service ran its original `render_stripe_probe.py` with a valid masked restricted Sandbox credential and returned `status: ok`, `mode: sandbox`, `transport: stripe_https_get`, `execution: render_private_shell`. It verified the paid current-cycle renewal, signed licence, pinned download and local revocation. The gateway recorded 10 authenticated reads and 4 audit records. Archive SHA-256: `2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195`. The on-disk receipt was read back from the private persistent mount, mode 0600, SHA-256 `6f583202e6c555ab704fd727be4e92737369629cff1fcbe184f419cc4895e2a8`. This supersedes the earlier failed credential attempt as the latest hosted Sandbox result. Gateway ingress was TLS loopback only, no public ingress, zero Stripe writes, no live charge. It does not validate a public Stripe webhook or production customer delivery.


### Independent full regression — 2026-11-30 UTC

The original verifier passed on PR #24 head `169838fd8a26a411f601f6b8031fe25bec6b8bb1` and runtime freeze `3c3c4697b4944532789ba52b20d4e1d26e55f14f`: **85/85 manifest files matched**, **321/321 tests passed** in 25.028 s, exit 0, no skips. Python 3.12.14, cryptography 46.0.4, SQLite 3.53.1. The pinned Sandbox archive matched SHA-256 `2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195`; private test log SHA-256 `24c9eac4158b8f99fed1492c32747486bce9d15844962b6abbdde160f938aab1`. Run: unchanged `recovery/verify-commercial-039.py`, verified reconstructed checkout, separate Linux network namespace, loopback only, no credentials. This supersedes the historical partial counts below, not the hosted acceptance gates. No hosted CI, real Stripe request, Render deployment, payment, or customer delivery in this run.




### Render Sandbox follow-up — 2026-11-30 UTC

On the existing private Render Sandbox, the deployed original probe returned `ready` with unauthenticated Stripe HTTPS `401`, `private_service: true`, and `stripe_writes: 0`. No previous saved proof was present on the sandbox disk. The full masked run returned `not_validated` in `sandbox_renewal` with authenticated request HTTP `401`, `stripe_writes: 0`. Separately, the Stripe connector verified that the exact existing sandbox subscription is active and its latest USD 19 invoice is paid with reason `subscription_cycle` and `livemode: false`. Connector authorization is not the hosted probe credential. A valid restricted Sandbox credential is still required. No payment, production operation, setting, or tax change.

Latest freeze: source 3c3c4697b4944532789ba52b20d4e1d26e55f14f, 85 runtime files, 321 expected tests. All 83 preceding runtime blobs unchanged, two added. Actual targeted local run: 61/61 passed (11.906s), seven new private operator handoff tests and 54 existing Live tests. Both new runtime hashes match tested bytes. Full regression remains pending; no complete private checkout mounted. Private handoff is saved locally, not delivered. No Stripe or Render changes, actual payment or additional cost.


Latest freeze: source cb730db9d8bde5f4f565be0b5d2f7c55759f3db1, 83 runtime files, 314 expected tests. All 81 preceding runtime blobs unchanged, two added. Actual local targeted execution: 54/54 passed (12.946s), five new package tests and 49 existing Live tests. Both new runtime hashes match tested bytes. Private candidate archive built locally, 17,941 bytes, SHA-256 9cbc59d20c6fc1d12de343aac6c689738b75c67e836f1a8bd1ac274ce3568b88. Original pinned Sandbox archive unchanged. Full regression and hosted acceptance remain pending. No Stripe or Render changes, payments or additional cost.


Latest freeze: source 2e61ad2aeed2f79c46fe66c6f31bf03d2f1bb0d4, 81 runtime files, 309 expected tests. 76 preceding runtime blobs unchanged, two intentionally refactored, three added. Actual local targeted execution: 49/49 passed (9.483s), six new client-only tests and 43 existing Live tests. Five changed/new runtime hashes match tested bytes. The original pinned Sandbox archive remains unchanged; Live distribution package and full regression remain pending. No Stripe or Render changes, payments or additional cost.


Latest freeze: source 493ea95c5d7993d0562a2fc6303f36135ff0282f, 78 runtime files, 303 expected tests. 75 preceding runtime blobs unchanged, one issuer deliberately changed, two files added. 43/43 targeted Live tests passed (0.288s; eight new invoice fulfilment tests), three modified/new blobs verified against Git. Full regression and deployed acceptance remain pending; no actual Stripe or Render changes, no payment or additional cost.


Latest freeze: source 29d602428c3484e8f00e2a4bf862461f8d590fcc, 76 runtime files, 295 expected tests. All 74 preceding runtime blobs unchanged. 35/35 targeted Live tests passed (0.205s; seven new WSGI tests), eleven local blobs verified against Git. Full regression and deployed HTTPS ingress acceptance remain pending; no Stripe or Render changes, no payment or additional cost.

**Latest freeze (supersedes all previous counts):** runtime source 76010c6e12dbf60e7d51d3bf6458a741702868c2, 74 exact files, 288 expected tests. All 72 prior runtime blobs unchanged; two new blobs match the ten new Live webhook tests. Targeted suite 28/28 passed in 0.185s with no ResourceWarning. Require matched 74, tests and expected_tests both 288, exit_code 0 and status passed. Full regression pending. Live inbox is receipt-only; no public HTTP ingress, fulfillment or customer activation. No Stripe/Render mutation or payment.

**Latest freeze (supersedes all previous counts):** runtime source e43a18d0480580447294ed29deca032068bc31fd, 72 exact files, 278 expected tests. All 70 prior runtime blobs unchanged; two new blobs match the nine new licence tests. Targeted suite 18/18 passed in 0.095s with mocked HTTP, actual strict evaluator and disposable Ed25519 keys. Require matched 72, tests and expected_tests both 278, exit_code 0 and status passed. Full regression pending. Live primitives are operator-only, not yet integrated into customer delivery or the original archive. No deployment or payment.

**Latest freeze (supersedes all previous counts):** runtime source 4d1bff6725b403363281b0d071ddfa28c001b1be, 70 exact files, 269 expected tests. All 68 prior runtime blobs unchanged; two new blobs match the nine isolated passing mocked tests (0.021s). Prior 88 tests not rerun; no complete checkout execution or Stripe network calls. Require matched 70, tests and expected_tests both 269, exit_code 0 and status passed. The Live GET diagnostic is not integrated into the Sandbox gateway and is not a production authorization or issuance boundary. No Render changes or real charges.

**Latest freeze:** runtime source 0f781e493eadcfdf3db306595640e24a50879bfc, 68 files, 260 expected tests. 88 local tests passed in 2.824s including eight Live offline diagnostic tests. Local check-only: matched 34, missing 34, changed 0, unexpected 0, status preflight_refused, exit 3. Require 68/68 files, 260/260 tests, exit 0 and passed status in an independently verified full checkout. All older freeze counts below are historical. Stripe Live remains disabled; see README-live-review.md.

**Current freeze supersedes the historical validation below:** runtime source 065d9058fb9ac4e1f44b23828b20a2b23143d7d1, 66 files, 252 expected tests. 80/80 local tests passed in 2.780 s (nine new renewal tests). Updated checker and manifest hashes verified; local preflight matched 32 files, 34 missing, no changed or unexpected files, status preflight_refused. Full positive regression pending. Commands below remain unchanged; require matched 66, expected_tests and tests both 252, exit 0, status passed. The earlier 243-test freeze and its evidence below are historical, not the current acceptance target. Renewal is assisted, not automated delivery; see README-renewal.md.

## Freeze source and validate

Candidate runtime source commit: 902b082d8e64862f754639c1d6aea9a46ca3ae02. This release check adds no runtime files and does not increase the expected test count. Use an authenticated private checkout of the branch commercial/webhook-intake-0.0.39 including this release-check commit. The 64-file manifest is generated from the complete Git tree of the fixed source commit, not from the incomplete local copy. Use Linux with a trusted Python environment and cryptography==46.0.4 (the repository's pin). Perform the full check on a disposable machine or sandbox with external egress denied and loopback permitted. Do not load any real Stripe or production credentials. Do not modify Render, install paid infrastructure, or deploy as part of this step.

From the checkout root, with an existing private log directory outside the source:

```sh
python recovery/verify-commercial-039.py --source commercial/0.0.39 --check-only
python recovery/verify-commercial-039.py --source commercial/0.0.39 --log /private/validation/aevrix-039-full.log
```

The second command stages a clean temporary source copy of only the 64 verified files, checks them again and runs unittest discovery with a minimal process environment. The verifier is not itself a network isolation boundary or defense against a malicious Python installation, repository operator, or concurrent host filesystem modification. Keep both manifest and checker trusted; the Git blob identifiers are integrity checks against the chosen commit, not independent signatures. Preserve the log privately. Never overwrite a previous log. The JSON report must show status passed, matched 64, expected_tests and tests both 243, exit_code 0. Verify the log SHA-256 against the actual private log. Check-only success does not mean tests passed. If missing or changed files, unexpected runtime files, dependency mismatch, failed/omitted tests or a timeout occur, stop and investigate; do not lower the test count or change the archive pin.

## Local evidence (2026-11-29)

Actual local run against the 30 available exact Git blobs: 71 tests passed in 2.557s, exit 0, Python 3.13.5, cryptography 46.0.4, SQLite 3.46.1. Log SHA-256 173069268051963cff6cb7c704793dfe77693404a4af9837d23a02c74bc9b207. Manifest check refused the incomplete source (30 matched, 34 missing, no changed or unexpected files). A separate harness exercised the checker internals with only the available files and a temporary expected count of 71: the staged run passed 71 in 2.866s. With the actual expected count of 243, the same available subset was refused despite unittest exit 0. Additional harness checks demonstrated altered, extra and missing file detection and refusal to overwrite an existing log. The full positive release check has not run; the original Professional ZIP and historical test files were absent locally. No production credentials or external Stripe calls.

Checker blob a3ddfe565768c896800682300906178860e84502; manifest blob d0eb55f277d5d6b64d72fc5c5062fbbd529ac04d.

## Minimal launch sequence

1. Obtain the full independent regression report above. Do not merge PR #24 into main before checking its dependency on PR #23 and preserving Dot's work.
2. Rehearse the composed app on the already authorized private Render service or an isolated owner-controlled staging environment, using separate synthetic state, a trusted TLS boundary, and the original verified release archive. Keep the existing site's preview and production-like service untouched until the exact deployment plan is approved. Confirm actual signed Stripe Sandbox event reception, a completed current paid Sandbox Checkout, owner-approved onboarding, claim, activation, download, duplicates, refund/revoke denial and restart persistence. A real provider webhook needs an explicitly approved, secured ingress; private Render Shell alone does not prove external delivery.
3. Resolve ongoing subscription service: the current short-lived invitation and claim grant require operator intervention after expiry, and invoice.paid receipts are not automatic renewal. Decide and test a supportable renewal/recovery workflow before accepting recurring customers. An assisted pilot may be simpler than full self-service, but it must have a defined identity, delivery, cancellation, renewal and support procedure.
4. Implement and review a separate mode-bound Live policy with distinct keys, database, checkpoint, webhook secret, product/price and trusted client configuration. Sandbox evidence and tokens must never cross modes. Preserve existing fresh entitlement checks, duplicate handling, refunds/disputes and fail-closed delivery. Current server and client intentionally reject Live; a configuration switch alone is unsafe. Price/currency/tax handling must match actual obligations and customer charges; do not assume the present zero-tax fixture is a legal production policy. Review merchant terms, privacy, cancellation/refunds and price display.
5. Obtain explicit owner authorization for the exact paid activation/deployment and any additional recurring cost. No Live Checkout link, actual charge, public credential exposure or service modification is authorized by passing this checker.

No new paid resources, runtime change, Live activation or Render deployment in this commit.


## Expanded regression checkpoint — Live and Sandbox client

At commit `07b2038499a6c483c2a26e6ab8b78645d44899c5`, the local subset was expanded by three exact historical files (`test_advisor.py`, `test_license_guard.py`, `example.synthetic.json`). All 25 available runtime/fixture blobs independently match the 85-file release manifest. Executed `python -B -W error::ResourceWarning -m unittest discover -v` with a minimal environment: 96/96 passed in 16.392s (61 prior Live tests rerun, 35 historical Advisor/Sandbox licence tests). Log SHA-256 `f3ba4b0f91290f34ebfef0507055808a6f8f0d394e9691933b633249d56cc138`. Cryptography 46.0.4. The 60 remaining manifest files were not locally mounted; 225 expected tests have not been executed in this run. Full 321-test acceptance remains pending. GitHub connector returned the original archive in base64 but no complete checkout was transferred; no PR workflow run reported and runner status could not be verified. No runtime changes, no deployment, no Stripe modifications or payment. Preserve the frozen manifest/source and keep purchases disabled pending acceptance.
