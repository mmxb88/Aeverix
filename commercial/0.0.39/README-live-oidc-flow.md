# AEVRIX Professional browser sign-in

Offline review branch. The server starts the authorization-code flow with
random, independent state, nonce and browser binding, and a PKCE S256
challenge. The PKCE verifier never goes into the redirect. The flow
issues a host-only, secure, HTTP-only, Lax cookie for the top-level
return. The return spends the state exactly once, only with its matching
cookie, before the code exchange; a failed exchange requires a new login.
It then verifies the signed ID token and resolves the known buyer only.

Pending attempts are bounded, process-local and expire after five minutes.
Unsigned, expired and unmapped identities cannot continue. Another process
or a restarted instance rejects the pending callback; for multiple workers
use a shared database with atomic consume before sending production traffic.

This does not start a web server or create an application session. A trusted
HTTP adapter must reject duplicate query/cookie parameters, apply no-store
and Referrer-Policy: no-referrer, clear the pre-auth cookie on successful
handoff, and issue a new short-lived session (not accept a bearer ID token)
before Checkout. The token exchanger must pin its configured endpoint,
enforce TLS, use a bounded timeout, and never log state, code, verifier,
cookie, ID token or personal data. No identity provider or payment service
was contacted. No Stripe Live, Render or buyer-facing changes.

References: [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) and
[RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html).

## Evidence

- Based on private review commit `a6a702bc6fca1b10a6f9f0c7d562782704832f55`.
- Six new focused tests passed with synthetic identities, ephemeral RSA keys
  and a fake code exchanger, including simultaneous callbacks.
- Full Python 3.12 / cryptography 46.0.4 suite in a clean environment:
  389 passed in 33.271 s, output SHA-256
  `610ce658499dc7507794d5e1989d78d927f7e3fa1c6890d508fa79e259a97cf8`.
