# Optional two-hop Sandbox Checkout receipt capture

Do not enable this application on Live, or register a destination merely because
the code exists. This public-facing WSGI handler is intended only for a dedicated
Sandbox's exact fresh bound Checkout. It accepts no customer credentials,
redirect identities, or caller-chosen destination. It verifies Stripe's exact
raw body and signature, Sandbox mode, event kind and the single operator-pinned
test Checkout session before a relay request. No raw request is written to disk
or returned. It returns 204 only after the fixed private HTTPS receiver has
authenticated the same receipt and committed the minimal Inbox record, or
recognized a committed duplicate. The capture requeries no payment and grants
no invitation; the private CLI does that independently.

Construct `SandboxCapture(..., allow=True)` with independently known public HTTPS
origin, private receiver HTTPS origin, trusted private receiver CA file, exact
persisted `cs_test_...` binding, applicable Stripe Sandbox destination signing
secret and the matching short-lived private relay token. Keep the two secrets
in private operator-provisioned server memory only and out of code, arguments,
browser, logs, and build environments. Use dedicated private auth and the same
durable Inbox accessible to the CLI. The receiver must not expose a receipt
read/download route or accept a caller-supplied receiver URL. The app creates
no destination, service, ingress, account or storage. There is no generic
public listener, runtime provisioner, or automatic mode selection.

The TLS infrastructure and production-grade HTTP listener must enforce the raw
exact target, request/body/header size, absolute read and response deadlines,
no duplicate Host/signature/framing, no ambiguous length/transfer encoding,
trusted scheme and no proxy bypass; WSGI alone cannot ensure them. Disable all
request body, internal header and credential logging before capture. The
implemented relay requires TLS 1.2 or later and independent CA+hostname
verification, follows no redirect, and cannot select an internet target from
inbound request data. Network and signing secrets are not shared with Live.

Subscribe only to `checkout.session.completed` in this dedicated Sandbox.
Unmatched events are not acknowledged as success. Plan the short relay window,
one Checkout and the receiver permit together; expired or temporarily
unavailable private receiver produces a retryable failure, not a false ACK.
Do not weaken the signature or permit expiry to obtain a successful test.

Same-region hosting is not proof of private reachability or durable storage.
The existing isolated public Render verifier acknowledged minimal metadata but
does not provide these capture/relay guarantees. Free Render local SQLite is not
durable across restart, spin-down or redeploy. No hosting was changed here.
The regression uses separate actual TLS listeners on loopback and synthetic
signatures, not provider connectivity or hosted acceptance.
