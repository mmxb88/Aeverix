# Private Sandbox claim capability — candidate

This internal module is the next stage after authenticated webhook intake and trusted ownership approval. It does not independently authenticate a human or create a customer account.

1. A trusted operator verifies ownership independently, prepares the existing private fulfillment plan, and calls Claims(private_directory).prepare(plan_path, ttl). The directory must exist with private permissions. A separate 256-bit random claim secret is generated, with a fixed lifetime of at most 24 hours. The returned capability must be sent only via an independently authenticated private channel to the approved recipient. Never log it or put it in a URL.
2. The private exclusive grant file is keyed by SHA-256 of the Checkout session identifier and contains the validated plan, hashed claim secret and expiry. It does not store the raw claim secret. The embedded plan still contains the raw invitation token, requiring the same protection as the original plan. Keep both on durable private storage; fsync of the parent directory and encrypted backups remain operator requirements.
3. Claims.claim(capability, inbox, store, get, price, product) refuses malformed, unknown, expired or wrong secrets before any Stripe lookup. It reuses the existing strict Checkout verification and audited registry with a trusted checkpoint, confirming the receipt and payment on every retrieval. The validated grant plan is passed directly to the internal fulfillment API; it is not reloaded from a second file. The expiry guard runs inside the registry write transaction, and the claim rechecks expiry and active invitation before returning its token.
4. A retry returns the same token rather than rotating or extending it. This is deliberately repeatable within the grant lifetime to tolerate response loss. It is not a one-time token or exactly-once external delivery guarantee. A revoked or replaced invitation, an expired grant or failed payment proof prevents retrieval. A race after successful commit can still result in issuance without delivery, and payment/revocation can change after the final check; access must always be independently authorized by the existing gateway.
5. Duplicate grant creation refuses overwrite. A lost claim secret requires explicit operator reconciliation. Do not automatically delete or recreate files, and do not use the grant directory as a public document root. Directory size, retention, runtime rate limits, independent identity proof, customer HTTP transport and renewal workflow remain release gates. No Stripe Live support or public endpoint.

## Validation

Local Linux Python 3.13.5, actual existing Checkout, registry, HMAC, replay fixtures and webhook HTTP test suite. Executed python -W error::ResourceWarning -m unittest discover -v in the retained local source subset: 42 tests in 1.083s, OK, exit 0, no skips or ResourceWarning in final log. Ten new tests cover receipt and payment proof, malformed/wrong capability, retry and reopening, exclusive grant, expiration including during payment lookup, refund/revocation, 12 concurrent retrievals with one issuance/audit record, private permissions and failed audit. A previous test connection was explicitly closed to remove a ResourceWarning. The 172 parent tests were not rerun; expected full combined suite 214.

Verified Git hashes of exact tested changed files:
- server/fulfillment.py: 7b06cc741d58fb61051fe9076e80da359c9d8e11
- server/delivery.py: 8a8ef7dd6966dab7d36a1430a3283b2cbb876b9f
- test_delivery.py: d48d1a30dd99f957366775851f993fd14c23018a
- test_webhooks.py: ef8f700cb57134d8ba17d1bd74be6a5b5b22bba2

No network Stripe calls, real keys, new service, live payment or additional expense. Next: bounded customer-facing HTTPS transport and independent ownership provisioning; retain operator-approved Sandbox scope until verified.
