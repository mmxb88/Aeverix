# Commercial 0.0.39 — targeted audit validation

Linux, Python 3.13.5, SQLite 3.46.1, cryptography 46.0.4. Initial eight files matched Git blob hashes from b35d4ed819ea06150bf06a4db811cfa9ed4ef63f. Actual beta.py and license_guard.py used, no stand-ins. Initial 14/14 audit tests passed in 0.067s. Additional 64 invitations across eight workers produced 64 distinct tokens and valid records. A valid subscription ID with an embedded underscore was rejected by the audit module; corrected to match license_guard.ref (128 total characters maximum, alphanumeric/underscore suffix). Added concurrent writer and identifier boundary regression tests.

Final command: python -m unittest -v test_audit test_audit_registry test_audit_ops test_audit_concurrency
Ran 16 tests in 0.578s — OK. No skips or failures. Expected generic denial messages from negative CLI tests.

Final tested Git blob IDs:
- server/audit.py dbcda7cff411fca8739698ddac7922982d3ff158
- server/audit_ops.py 86783bdb2b2d4614a70219666b823ebd4bc57295
- server/invitations.py d5bc2b9fbf43dfa41bd31548d24f2234b7efdb65
- server/beta.py ba2b2a8e216113f9387a962658f5c351fc16587d
- license_guard.py 00a6f1cb6647412e42cb6ed48d4591d2a9f0549d
- test_audit.py 7e2e754a9fdc49558c24f669158ebb93f569c723
- test_audit_ops.py 6bf59df813152c0a9a24fb5d4a74fc7696d9299b
- test_audit_registry.py df93d81d897d6691ebf854baf33635765139ea8e
- test_audit_concurrency.py f0b32249ebd1318b594d5e2291c9a547099f7ba0

The full previous 127-test regression suite, gateway/CLI wiring and actual hosted delivery were not run. Container GitHub DNS failed; exact text files were transferred via connector and verified individually. 16 audit tests are not 143 verified tests. No Stripe calls, deployment, or expense. PR remains draft.
