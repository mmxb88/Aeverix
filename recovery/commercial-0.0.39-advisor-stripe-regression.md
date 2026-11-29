# Commercial 0.0.39 — Advisor and Stripe regression subset

Source commit: c133bbf9928fc143debc7ae1c0577cb9cfe65671. Existing 65-test subset retained. Three additional files retrieved and verified locally with git hash-object:
- test_advisor.py: d90149608e801d9c8d280de4b5d8c9aeec200536
- server/stripe_lookup.py: 9fb73d839628b8db039e2d16584b233b9d91fc50
- test_stripe_lookup.py: d9ff29af1d60271150e7c52fe89942a7e7be1daa

Executed 19 Advisor tests and five Stripe adapter tests with synthetic response fixtures. No Stripe network requests or credentials required. The five adapter tests are test_positive, test_denials, test_missing_fields, test_transport_guard and test_backend_failure. test_issue_then_refund was deliberately not run because the original archive is not present locally.

Final combined local run:
python -m unittest -v $(ls test_*.py | grep -v test_stripe_lookup.py | sed 's/\.py$//') test_stripe_lookup.StripeTests.test_positive test_stripe_lookup.StripeTests.test_denials test_stripe_lookup.StripeTests.test_missing_fields test_stripe_lookup.StripeTests.test_transport_guard test_stripe_lookup.StripeTests.test_backend_failure

Ran 89 tests in 10.249s — OK.
31 audit, 7 recovery, 11 activation, 16 license, 19 Advisor, 5 Stripe adapter. 69 of expected 158 tests remain. No functional code change, deployment, CI activation or billing action. Full regression requires the remaining files and original archive. Do not merge based on subset evidence alone.
