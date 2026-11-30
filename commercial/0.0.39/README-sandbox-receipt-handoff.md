# Private push-only receipt handoff (Sandbox)

This optional bridge accepts only the original raw body and Stripe-Signature of
one pre-bound Sandbox Checkout from a trusted capture at an already authorized
receiver. It is **not** a new Stripe destination, public download, or Live path.
The caller may instead deliver directly to the private CLI Inbox. Never expose
provider webhook payloads or headers in hosting logs, URLs, or chat. Original
bytes and header values must survive capture; a JSON/reserialized copy, invoice
renewal event, event ID, or unsigned extraction cannot substitute.

- Use a dedicated private client and WSGI receiver over verified HTTPS; pin the
  operator-trusted CA, enforce exact Host and trusted scheme, limit each request's
  read time, and reject duplicate or ambiguous target/framing/headers before
  WSGI. Do not derive scheme or trusted identity from forwarded client headers.
- With the same private mounted Inbox that the CLI uses, instantiate
  `PrivateReceiptPush(pilot, external_origin=..., permit_path=...,
  webhook_secret=..., allow=True)`. The dedicated private operator has already
  independently confirmed the buyer and persisted new Checkout binding. No server
  or user identity provider is included, and the application adds no fetch route.
- The operator creates a distinct fresh random 32-byte base64url relay token
  (43 characters), distributes it confidentially to this one sender, and creates
  an owner-only permit file containing `session` (exact committed test ID),
  `token_sha256` (digest, never token), integer `created` and `expires` in
  epoch seconds, at most 300 seconds apart. The receiver checks both permit age
  and Stripe signature age. Do not place secrets in flags or logging.
- Keep any source-side raw event and signature files solely in an owner-only
  private temporary directory and transfer in under five minutes using:
  `python -m server.sandbox_receipt_handoff --allow-private-sandbox-push
  --receiver-origin https://private-review.example.invalid --ca-file /private/ca.pem
  --body /private/raw --signature-file /private/stripe-signature`.
  Opaque relay credential is prompted without echo. The same certificate-host
  trust must be verified independently. No proxy or redirect is followed.
- HTTP 204 acknowledges the authenticated, matching receipt only after existing
  SQLite commit, or a known duplicate; it conveys no entitlement. The Inbox
  retains the minimal signed receipt record without body/signature/token.
  `sandbox_acceptance claim` still performs fresh exact paid Stripe readbacks.
  No network receiver, capture shim, account permissions, or deployment is
  provisioned by this module. A truly private hosted topology and durable shared
  Inbox are prerequisites; normal free Render local SQLite is ephemeral.
