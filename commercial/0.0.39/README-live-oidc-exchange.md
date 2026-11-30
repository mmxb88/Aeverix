# Fixed token exchange for AEVRIX sign-in

This private review candidate connects the browser sign-in flow to a
preconfigured OpenID Connect token endpoint. The adapter pins the HTTPS
destination, callback URL, and client ID, uses a verified TLS connection
(minimum 1.2), and sends the one-use authorization code and PKCE verifier
with the configured confidential-client authentication. It never follows
redirects, rejects ambiguous framing and unexpected responses, limits
the response body to 32 KiB, and returns only the ID token to the existing
signature, issuer, audience and nonce verifier.

The client-secret Basic authentication method must be explicitly
supported by the selected provider registration. No automatic discovery
or production credentials are included. The timeout is a three-second
socket inactivity timeout, not a DNS or total-request deadline;
production must enforce an outer request deadline and prevent sensitive
request logs. The extra CA parameter is for trusted operator configuration
and is used here only to verify the loopback certificates.

The end-to-end test covers two independently verified HTTPS connections:
the browser-side test client to the AEVRIX sign-in gateway, and AEVRIX to
a mock token endpoint. It checks exact buyer mapping, a usable short
session, and rejection of callback replay without a second exchange.
There is no real identity provider, Stripe, Render deployment, or
production Checkout in this test.

References: [OpenID Connect Core §3.1.3](https://openid.net/specs/openid-connect-core-1_0.html#TokenEndpoint)
and [RFC 6749 §2.3.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.3.1).

## Verification

- Base private review commit: `1fe1d7dbe75a489610b7a2fd351f7b30d26d5026`.
- Five new tests, including real loopback TLS on both legs, TLS trust and
  hostname rejection, fixed HTTPS request and rejected redirects.
- Full clean local suite: 397 tests passed in 37.155 s. Log SHA-256:
  `0297cb89cbef474ac8a069eefa66c45f5684a03057a6aa8b489c83ea671b09a3`.
