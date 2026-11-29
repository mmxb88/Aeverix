# Commercial 0.0.39 — invitation and key rotation regression subset

Source commit: 3763e2408bd78bf25f174121c65828f59159c940. Four additional files were retrieved through the private GitHub connector and reconstructed locally. Final git hash-object results matched the repository:

- server/key_rotation.py: 8a5ca7cf2f0991f8a2306e38ec9b0c296cdc8334
- test_key_rotation.py: ca83a472b229117425f422f7493c7a8ec39f4c2e
- test_beta.py: 6c1eb6674640652885bae89079dd308bee31ebe4
- test_invitations.py: aa45e466e00a42dcec8fa06ea716175f47f87057

Seven original StoreTests and six original RotationTests passed (13 tests, 0.090s). The combined existing subset was then rerun: 114 tests in 10.273s, OK, no failures or skips within the selected suite. This is 33 audit tests plus 81 historical tests, not complete release acceptance.

Selection: all retrieved test modules except test_beta, test_invitations, test_key_rotation, test_checkout, test_run and test_stripe_lookup were loaded in full. Included test_invitations.StoreTests only; RotationTests except test_restart_renewal_and_revocation; CheckoutTests except test_positive_and_refund and test_checkout_to_http_activation_and_download; RunTests except test_valid_config_no_network; StripeTests except test_issue_then_refund. No archive was substituted. Test selection count asserted to be 114. No Stripe calls, live credentials, CI or deployment.

46 of 160 expected tests remain unexecuted. The archive's existing Git blob is d416aa22ebc36263f2202ed2c6a161d939ee30ca; the connector returned its base64 representation in a previous fetch, but the actual archive has not been transferred into the local test directory and its local SHA-256 has not been verified. The generic blob-fetch route rejected binary data. On an authenticated full checkout, verify professional-original.zip SHA-256 equals 2c05a7bdd3a4a7e1605688a086105a2ade394c0cd22064033027611592ae8195; use the existing requirements and run python -m unittest discover -v from commercial/0.0.39. Record source commit, test count, skips and exit status. No merge until the full regression and operational review are complete.
