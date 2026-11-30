# Google OIDC signing-key format preflight

The verifier can accept a bounded snapshot of Google-format public
RSA/RS256 keys. The parser rejects duplicate JSON members or key IDs,
non-signing or private key data, unsupported sizes and exponents, and
noncanonical integers. Synthetic RSA keys prove integration with the
existing signed token verifier. This is not a key-fetch or rotation service.
Only accept snapshots from trusted operator configuration or a separately
implemented fixed-source authenticated fetch. Do not accept a JWKS URL
or keys supplied by the token or the browser.

Google Cloud OAuth client creation was not completed: the console returned
HTTP 403 in the cloud browser. No test or production Google client was
created, and no credentials, billing, Render, or Stripe settings changed.

Local suite: 400 passed (37.927 s), including three new signing-key tests.
Log SHA-256: `c2b613ee5ad78d5adf24adf05609a7476183e87899c4074b1a45f66b085a35a5`.
