# Render ingress review — no deployment

The authenticated Sandbox renewal on Render private Shell is already verified. It proved new Ed25519 licence issuance, pinned archive integrity and local revocation against a paid Stripe Sandbox renewal, but did not expose a public route.

## Verified platform constraints

- The paid private Sandbox and its persistent disk are in Oregon. The old free public Go probe is in Ohio, does not have a persistent disk, and its deployed commit is no longer retrievable through the current private repository connector. Do not modify either as part of this review.
- Render does not move an existing service between regions. Free web services can call paid private services in the same region, but have no persistently mounted disk themselves. Any acknowledgement from an edge relay must follow successful durable commit at a separate receiver, not storage on the free edge.
- The Hobby workspace had room for a small, bounded Oregon Sandbox rehearsal within included quotas when checked on 2026-11-30 UTC. This is not a production availability or budget guarantee. Do not order any compute or disk without explicit approval.

## Acceptance order

1. Keep the catalogue unavailable. Rehearse signed receipts and authenticated delivery separately before enabling any external Stripe destination. Use a dedicated Sandbox account and signing secret; do not use Live credentials for staging.
2. Confirm the public receiver’s exact HTTPS origin and route, hard limits and request deadlines, raw signed body preservation, and a provider-supported trust boundary for TLS and Host. No blanket trust of externally supplied forwarding headers. Never log payloads, bearer tokens or keys.
3. Forward only the scoped test events into an authenticated, durable, isolated Sandbox store. Acknowledge only after commit, prove idempotence across restart, and verify the event separately from payment and access. Check that client provisioning requires trusted buyer authentication plus fresh authoritative billing evidence, not a browser redirect.
4. From a paid test Checkout, verify renewal, one signed licence on repeated retrieval, the exact protected archive, refund or revocation denial, and restart recovery. Only then consider a separately authorized Render Live service. Maintain distinct state, signing keys, webhook secret, product/price, and public origin.
5. Validate the merchant’s registration status and permitted sales geography before publishing Checkout. The current fixed-price synthetic handlers are not a tax determination.

Sources: [Render regions](https://render.com/docs/regions), [Free services](https://render.com/docs/free), [private network](https://render.com/docs/private-network), [Render web services](https://render.com/docs/web-services), [Stripe webhook verification](https://docs.stripe.com/webhooks).

No service, endpoint, secret, Checkout, charge or configuration was created in this review.
