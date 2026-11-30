# Commercial 0.0.39 — fixed release validation and activation gates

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
