# Close two Live Checkout release blockers

Taskora Live's exact AEVRIX Professional price was read back as USD 19/month and active. Its product was inactive, the account had no Live webhooks, and all five existing Payment Links were checked by line item and did not sell AEVRIX. Render’s existing public edge was still Checkout-closed.

This private candidate adds a separately gated Stripe Live Checkout creation adapter for this one price, retaining a read-only validation credential and requiring a distinct scoped write credential at deployment. An explicit operator enable flag and a server-side permit are required before any POST. The existing durable intent supplies the bound Customer and idempotency nonce. The adapter verifies the provider's returned open and unpaid session and exact Stripe Checkout handoff; it does not accept a client-provided price or URL. It is not mounted anywhere.

The Live reader now keeps the bounded Stripe tax fields needed by the verified-money policy. Earlier, a legitimate tax-bearing line was declined by the transport before the policy could evaluate it; the Sandbox transport still declines nonzero tax. No rate, registration or tax code is changed.

Targeted execution: 24 checks passed in 2.823 s. Test log SHA-256: `a28c74a34c95477325e366d77f7edb1c514a2530bd31bc5dfddabe9b03c8725e`. The Stripe requests were recorded by a mocked transport; this is not a Live session, charge, deployment or sale. It does not prove market eligibility.

Remaining commercial gate: attach separately scoped production secrets on the private Render runtime, precommission state without the Sandbox credentials, wire the signed webhook relay and license routes behind the existing public edge, and mount a gated authenticated Checkout route. Confirm hosted signature, durable receipt and delivery without charging a card. Stripe billing address collection does not by itself restrict sales jurisdictions; leave Checkout closed unless the intended market policy is ready. No new paid service.
