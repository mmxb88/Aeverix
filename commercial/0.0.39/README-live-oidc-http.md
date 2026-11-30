# AEVRIX Professional HTTPS sign-in candidate

The WSGI adapter exposes same-host HTTPS start, return, session status,
and same-origin POST logout. It rejects duplicate login callback fields
and cookie names. The callback clears the pre-authentication cookie and
issues a new opaque, HttpOnly, Secure, host-only session cookie with a
ten-minute lifetime. Re-login invalidates the previous session and each
session use rechecks the exact enabled buyer/customer pair in SQLite.
No account data is returned by session status.

This is a single-process in-memory session store. Restart requires
signing in again. Production ingress must enforce canonical raw paths,
reject ambiguous request framing and headers, and exclude callback query
strings and cookies from access logs. Terminate TLS at a trusted ingress,
configure the exact callback origin, and do not trust client-supplied
forwarding headers. Do not connect browser sessions to paid operations
until the real identity provider exchange and client flow are verified.

The local integration uses real HTTPS on loopback with trusted test
certificates, signed mock-provider tokens, and synthetic buyers. It
does not send requests to an identity provider or Stripe, create a
customer, or modify Render or any live service.

## Evidence

- Base review commit: `ce604f46b401ea9a2e19d23d119d0b3a9fbef247`.
- Three new HTTPS integration tests passed: login/logout and replay denial,
  ambiguous request denial before exchange, and rotation/expiry/revocation.
- Full local suite: 392 tests, 35.525 s, Python 3.12 / cryptography 46.0.4.
  Log SHA-256: `992a836ca9ce33e1cbb10e16cf73155202bc5f6a416e1c3c0a6bedc99fef10a0`.
