# Operator-assisted Sandbox onboarding

This is an internal operator CLI for a paid or pending Sandbox Checkout whose ownership has been independently verified. It does not create Checkout sessions, establish identity, perform a payment lookup at preparation time, or send credentials automatically. Actual claim still requires a matching authenticated receipt and fresh paid Stripe evidence through the existing gateway.

Use the existing hosted config, restricted test environment, private persistent state and existing grant directory. Keep the operator-only bundle and customer handoff files in controlled private directories, outside any public document root. Example (synthetic identifiers and private paths; never put actual credentials in the command line):

```sh
python -m server.onboard --config /private/hosted.json --grant-dir /private/grants --bundle /private/operator/customer.json prepare --session cs_test_EXAMPLE --customer cus_EXAMPLE --subscription sub_EXAMPLE --ownership-verified
python -m server.onboard --config /private/hosted.json --grant-dir /private/grants --bundle /private/operator/customer.json publish --client-config /private/handoff/client.json --capability-file /private/handoff/capability
```

Only set --ownership-verified after an independent ownership check. Prepare constructs an operator-only bundle containing the private invitation, a separate random claim capability, and the expected trusted client connection. Publish validates the bundle and current host/signing trust, expiry and target path separation, then creates the grant and two customer files. Do not transmit the operator bundle; deliver only the connection config and capability over an independently authenticated private channel. Client recovery uses the existing customer_client claim prompt. No plaintext secrets printed by the CLI.

File publication uses a private temporary file, file fsync, an exclusive hardlink to the destination and POSIX directory fsync. An already existing exact file may be reused; different bytes are refused. Keep the bundle: after partial publication retry publish with the exact same bundle, rather than re-running prepare. The three outputs are not a single atomic transaction; if a conflict occurs after grant creation, the already-created grant remains, and an operator must reconcile. A power failure may leave a private temporary file that requires safe operator cleanup. Hardlink support and directory fsync semantics depend on the actual filesystem; Linux was tested locally, not Windows or Render. Do not interpret this as a cross-host durability proof. On Windows independently secure ACLs and verify filesystem support. Protect the raw token and capability in operator files as secrets, with durable access-controlled backups and retention.

## Validation

Local Linux, Python 3.13.5: six onboarding tests in 0.112 s, OK; all available 71 tests with python -W error::ResourceWarning -m unittest discover -v in 2.782 s, OK, exit 0. Log SHA-256 d23438be4849349055cc2a8353414f47532e7098a4612a1d4d68f9a392239254. 28 existing source/fixture/test hashes match the exact parent Git tree 6b58a1c6043ba3047e6371f97cbcdc6963fcfdd8. New Git blobs:
- server/onboard.py: 053566110901de2cebacec51a3166131343eb3f4
- test_onboard.py: 48cd722d99e1438888fbcce1a564e4336e5a1755

Tests cover actual grant publication and claim using synthetic Stripe fixtures, private files, repeat publish, interrupted publication and retry, conflicting output, expiry and changed connection, path aliases and Live session refusal. No real Stripe request or deployment. The prior 172 historical tests were not available in the local subset. Expected combined suite 243, pending independent full checkout regression. CLI invocation against the actual hosted environment and whole-volume recovery are not tested here. Public customer signup, independent automated ownership verification, customer transport of capability, public ingress, actual hosted Sandbox acceptance, renewal and reviewed Live mode remain open. No change to Render or payment settings.
