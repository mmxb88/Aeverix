# Google Sandbox: authorization code in the form body only

The hosted test requests `response_mode=form_post` and accepts the callback
only as an exact, query-free POST of at most 4096 bytes, with a unique state
and code. The body is forwarded to the private Sandbox only across the
cert-pinned and grant-authenticated HTTPS hop. The probe does not cache or
log the body, and redirects to a clean URL. The pre-auth cookie has a
five-minute expiry and `SameSite=None; Secure; HttpOnly` for the cross-site
form POST. The application session remains `SameSite=Lax` and expires in
ten minutes. One-use browser binding, signed nonce and PKCE remain mandatory.
Callback origin is not used to identify a user; explicit foreign origins
are rejected. Browser Origin can be absent or opaque.

The test drives both Render adapter entry points over real loopback TLS,
with a synthetic Google exchange and signed fixture identity. It verifies
query callback refusal, duplicate/oversize rejection, trust separation,
payment route disabled, no code in the post-login redirect and failed
replay. It does not exercise an actual browser's cookie policy, Google's
live behavior or Render-side logging. Audit log drains with an inert canary
before authorizing a real code. Nothing has been deployed.

References: [Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html)
and [Google discovery metadata](https://accounts.google.com/.well-known/openid-configuration).

Full local suite: 411 passed (42.321 s), including two new traced loopback integration tests.
Log SHA-256: `5e3dd3d651db12ceb94c7e7e7600a21cc1a13deb3da13cc4faca15fceb0e5916`.
