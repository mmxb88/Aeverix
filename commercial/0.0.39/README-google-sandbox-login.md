# Identity-only Google Sandbox service candidate

This factory can arm only on the exact private Render Sandbox service and
only with explicit opt-in and separately named Google test credentials.
It refuses any nonempty Stripe-named environment setting. The only mounted
routes are login, callback, session status and logout; Checkout, webhook,
licensing and download routes are deliberately absent. The process-local
synthetic subject mapping is not a Stripe customer or an account enrollment.

The key verifier fetches only the configured Google HTTPS key endpoint,
limits response size, does not follow redirects, caps key cache lifetime
at 120 seconds and throttles refresh attempts to once per 20 seconds.
Expired cached keys are not accepted if refresh fails. The mock key
fixture tests a key change, a throttled unknown key, and expiry on outage.

This module has not been deployed. For a hosted test, use a separately
armed temporary listener in the private Sandbox, exact-route filtering
at the existing HTTPS edge, a pinned TLS certificate and an authenticated
edge-to-private hop. Preserve the previous disarmed Stripe rehearsal,
redact callback query strings and cookies, and restore the edge after the
test. Do not forward or store raw Google subjects or credentials.

Full local suite: 403 passed (36.207 s), including three new pilot tests.
SHA-256 of the output: `62fe24852d9b68f472b58b55f81749cc823dfc485cfdc14a2705f1c0e9ca8d3c`.
