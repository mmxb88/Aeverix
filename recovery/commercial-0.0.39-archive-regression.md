# Commercial 0.0.39 — original archive regression

Source commit: 32f0c2e78c062fb86af4fe5fd0f28c675c3e7084. The private connector returned the archive as base64, transferred in six blocks into the local test environment. Decoded 13,620 bytes, independently verified:

- Git blob: d416aa22ebc36263f2202ed2c6a161d939ee30ca
- SHA-256: 2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195
- unzip -t: all nine archive entries passed.

Executed python -m unittest discover -v in the existing local verified source subset with original archive restored. Ran 127 tests in 17.498s — OK, no skips or failures. 13 additional original tests previously excluded by missing archive are now executed: five Beta tests, three registry HTTP tests, two Checkout tests, one Stripe lookup test, one launcher test, one signing-key restart test. Prior 114 tests rerun. This is 33 audit and 94 historical tests, not the entire original 127-test baseline. The remaining 33 historical tests belong to test_gateway.py (12), test_remote_client.py (11), test_acceptance.py (6), test_stripe_replay.py (4); these modules and required support files have yet to be transferred and executed. Expected total 160.

Actual original archive used, synthetic payment evidence in local tests. No real Stripe requests, hosted renewal or live payment, CI, deployment or additional costs. No runtime modification.
