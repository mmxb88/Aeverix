# Aevrix Capacity Advisor — Professional candidate 0.1.3-pre

Prepared for Maher Daoud-Brikci. Private evaluation deliverable; commercial licensing terms and release approval remain to be established. This package is separate from the public MIT Aevrix engine and does not restrict any existing MIT functionality.

Python 3.10+ with the pinned cryptography dependency (tested locally with 46.0.4). Run locally; no payment or telemetry requests. Install dependencies from a trusted source.

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest -v
python3 advisor.py example.synthetic.json --workload arithmetic --agents 32 --license-file /private/license.txt --trust-config /private/trust.json --min-trials 3 --min-rate 200 --max-p99-ms 150
```

Input: a JSON array of trial records. Each record contains `workload`, `agents`, `environment`, `revision`, `trial`, `vcpu`, `memory_mib`, `attempted`, `completed`, `elapsed_ms`, `p99_ms` (null if zero completions), `peak_mib`, `oom`, `outputs_verified`, and optional `usd_per_hour`. Use the same workload identifier only for identical workload shape, policy, inputs, and timing definitions; use separate environment/revision identifiers for noncomparable conditions. Trial identifiers must be unique within a configuration. Memory peak and limit must be measured by the same accounting mechanism. The caller must verify raw measurements, independence of repetitions and prices; the advisor does not authenticate them.

A qualifying configuration meets every threshold in every supplied trial: minimum completed fraction, minimum completed requests per second, maximum successful-request p99, maximum peak/limit fraction and zero OOM. The advisor requires at least three trials by default. It recommends the lowest supplied hourly price if all qualifying configurations have prices, otherwise uses lexicographic vCPU then memory. It never ranks different environment/revision groups together. The optional cost field is caller supplied, not a live cloud price. The output is an observed-data decision aid, not a prediction, formal statistical confidence interval, SLA or universal performance claim.

The example dataset is synthetic and does not establish actual Aevrix performance. No production entitlement enforcement, payment, distribution endpoint or commercial license terms are included. Keep this pre-release archive private until the release decision. The public Community edition is unaffected.

Version 0.1.1-pre adds deterministic configuration ordering, report schema version and explicit thresholds/matching-trial count, and rejects zero-completion evidence even with permissive thresholds. Six regression cases cover those changes, mixed and inconsistent cost coverage. Deeply nested malformed JSON is rejected by the CLI. The new report fields are additive; no production entitlement enforcement is claimed.

## 0.1.2-pre — offline sandbox license gate

The CLI requires an independently provisioned trust file and a signed license before reading trial input. Trust configuration is supplied by a trusted administrator through a protected local path. It contains exactly `public_key_hex` (32-byte Ed25519 public key as 64 hex characters), `customer_id`, `subscription_id`, `price_id`, and `live_mode` (false only). The license file contains the signed compact token from the trusted issuer, without surrounding JSON. No signing key is distributed. Do not put a license or private signing key in command-line arguments, public repositories or logs. No usable trust or license files are bundled.

The verifier checks the Go v1 domain, canonical JSON and base64url, Ed25519 signature, exact customer/subscription/price, sandbox mode, trusted local time and a maximum 24-hour lifetime. Invalid or missing files cause exit status 3 with no report; missing command-line arguments cause exit status 2. An isolated Go test using the local Aevrix billing implementation issued a synthetic license and verified it, then the Python CLI accepted it and analyzed nine synthetic trials. All 35 Python unit tests passed, including 16 license tests.

This is a cooperative offline gate, not tamper-resistant DRM: the user can edit Python code, replace the trust configuration or call the analysis function directly. Offline verification cannot detect refunds or revocation before expiration; local clock integrity and securely provisioned trust are required. Production license issuance, authenticated delivery, rights review, dependency security audit and actual workload validation remain pending. The real Stripe-connected Go acceptance test is separate and is not established by this synthetic interoperation test.

## 0.1.3-pre — local activation and renewal

With the trusted Aevrix sandbox beta service running locally, use:

```sh
python3 activate.py --trust-config /private/trust.json --license-file /private/license.txt
```

Enter the administrator-provisioned invitation at the hidden interactive prompt. The endpoint defaults to `http://127.0.0.1:8787/v1/license`; no other host, proxy or redirect is permitted. Only use on a trusted local machine with a private directory and independently provisioned trust configuration. The client verifies the signed response before atomically replacing the license file; failures preserve the previous file. Renew by repeating the command before expiry. No secret or license is printed, no signing key is bundled, and the endpoint is not intended for public Internet access. On Windows apply private ACLs to the directory.

All 46 tests passed locally, including 11 new cases using a loopback HTTP fixture. This proves client behavior against the fixture, not direct Stripe connectivity, live commercial availability, or tamper-resistant licensing. The remaining deployment acceptance requires the real Go beta service, restricted test API credentials and a valid administrator-provisioned invitation.
