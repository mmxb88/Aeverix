# AEVRIX Professional sign-in verification (offline candidate)

The buyer directory now has a tested path from a signed OpenID Connect
ID token to the exact, independently confirmed Stripe customer binding.
The verifier accepts RS256 only, with an explicitly configured HTTPS
issuer, client identifier, and bounded map of trusted RSA public keys.
It rejects other audiences, duplicate JSON members, unexpected JOSE
headers, invalid signatures, expired or stale tokens, and mismatched
nonces. Email and client-supplied customer IDs are not identity proofs.

This is **not** an enabled login route. The deployed application must get
tokens from its trusted authorization-code exchange, atomically consume
browser-bound state and nonce, use PKCE, manage signing-key rotation, and
establish a short-lived application session before exposing Checkout.
The public or browser-supplied ID token must not itself be used as a
Checkout credential. No discovery or remote fetch is performed by this
module. No provider was registered, no account contacted by the tests,
and no Stripe Live or Render configuration changed.

References: [OpenID Connect Core §3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation)
and [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html).

## Local evidence

- Base review commit: `50e53d0c7c5b760c588e5725ce00da8ccc70949c`.
- Python 3.12, cryptography 46.0.4, clean environment: `python -B -m unittest discover`.
- 383 tests passed in 32.975 s. The four new tests used ephemeral RSA keys and a synthetic buyer plus an isolated SQLite directory.
- Test output SHA-256: `2c5c24836a42c3550fb1b09555ccde1ffb498537c6975a7a6f849a1d1de91000`.
