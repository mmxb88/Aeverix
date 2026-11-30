# Private Sandbox Checkout acceptance

This optional local operator harness is not a public login flow, webhook delivery
endpoint, production rollout, or authorization to charge. Only a new Checkout
created against a previously empty, dedicated Sandbox binding can establish the
same transaction's server-generated reference. Do not import or retrofit a
historical paid Checkout. One authenticated buyer/Stripe test customer per store.

Prerequisites: a separately reviewed and isolated Stripe Sandbox with the test
customer, exact USD 19/month test price, product, permitted HTTPS return origin,
and access to a fresh authentic signed delivery of its matching
`checkout.session.completed` event. No Live account, price, key, card or webhook.
Use a trusted private terminal with no output recording. Do not copy the hosted
URL, receipt, signature, keys or invitation into chat, logs or CI.

In a trusted dedicated private filesystem, use the existing
`server.admin --db ... init`, `server.audit_ops generate-key`, `enable` and
`checkpoint` commands to provision a fresh invitation registry and checkpoint
prefix. Keep the authoritative audit prefix separately controlled; a different
directory is not proof of independence. Initialize a new Inbox with
`server.webhooks.Inbox.create(path)` and a new checkout state with
`server.sandbox_binding.SandboxBinding.create(path, authenticate=trusted_buyer,
price=..., product=...)` in a private trusted operator-only bootstrap. The
trusted buyer helper is a local operator function returning the independently
approved principal/customer, never a browser identifier. Use a fresh SHA-256
digest over a randomly generated 32-byte opaque token encoded as unpadded
base64url (43 characters), independently and securely delivered to the approved
pilot buyer. Put only the digest, 64-character lowercase hex principal and
test customer ID in a private JSON file with keys `credential_sha256`,
`principal`, and `customer`. Do not log the token or use an email address.

Create a private owner-only acceptance JSON containing exact keys: `binding`,
`inbox`, `invitation_db`, `audit_key`, `audit_checkpoint`, `approved_buyer`
(distinct absolute private paths), `return_origin` (trusted HTTPS origin),
`price`, `product` (exact Sandbox policy), and `api_version`. Reuse the same
configuration and state throughout retries; use POSIX owner-only files and a
private directory. Buyer token and restricted Stripe Sandbox API key are
entered only in hidden interactive prompts, not in flags.

1. Start the controlled test Checkout (no action without explicit flag):
   `python -m server.sandbox_acceptance --config /private/config.json checkout --allow-sandbox-checkout`.
   Open the returned validated `https://checkout.stripe.com/` URL in a trusted
   private browser and use only a [Stripe test card](https://docs.stripe.com/testing).
   Redirect pages confer no rights. An ambiguous creation outcome must be
   retried with the same state and nonce; never delete/recreate the store to
   retry. Do not open the URL in Live.
2. Obtain the actual raw webhook body and exact Stripe-Signature header from a
   trusted, already authorized Sandbox receiver; do not reconstruct or sign it
   yourself. If it cannot safely be captured or already exceeds the signature
   window, stop rather than weakening verification. Import within five minutes:
   `python -m server.sandbox_acceptance --config /private/config.json receipt --body /private/raw --signature-file /private/signature`.
   The CLI requires the endpoint-specific Sandbox signing secret via hidden
   input, verifies mode and exact bound Checkout session, and persists only the
   minimal inbox receipt. This runner does not register or operate a receiver.
3. Recheck and retrieve one audited private invitation:
   `python -m server.sandbox_acceptance --config /private/config.json claim --invitation-output /private/new-invitation`.
   The path must not exist and should be in an owner-only directory. The
   invitation is written exclusively; it is never printed. For activation and
   archive download use the existing strict TLS client with independently
   supplied trust, as in the separately tested Sandbox pilot. Retry only with
   the same authorized state. Exact paid invoice, mode, price, captured
   charge, refund/dispute status and receipt are rechecked; this is the initial
   Checkout only, not renewal.

The CLI has only been exercised against a synthetic sandbox transport, with
real private SQLite/audit state. No API request, payment, public listener, Live
activation or hosted acceptance is claimed by these tests.
