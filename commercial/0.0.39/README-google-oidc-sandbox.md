# AEVRIX Google OIDC Sandbox pilot: prepared, not enabled

## Target and access

- Existing public ingress candidate: `https://aevrix-webhook-sandbox-preflight.onrender.com`, Oregon.
- Proposed exact Web OAuth callback: `https://aevrix-webhook-sandbox-preflight.onrender.com/v1/signin/callback`. This route is not deployed; confirm that Google accepts the hostname in the owner’s test project before relying on it.
- Existing provider-side worker: `aevrix-sandbox-private-0vrm`, Oregon, remains private and retains its own disk. Do not open its port to the internet.
- Render Environment inspection found no evident OIDC configuration on either participating service. No variable values were revealed or changed. The public ingress is the existing disarmed webhook preflight, not an enabled login service.
- A Google Cloud project under the owner's control and a Web application OAuth client are required. Obtain authorization before creating the registration. Keep this a testing-only client, request `openid` only, start with one authorized tester, and do not activate Google billing or public consent.

## Verified public provider metadata

| Field | Expected exact value |
|---|---|
| Issuer | `https://accounts.google.com` |
| Authorization | `https://accounts.google.com/o/oauth2/v2/auth` |
| Token | `https://oauth2.googleapis.com/token` |
| Signing keys | `https://www.googleapis.com/oauth2/v3/certs` |
| Code challenge | `S256` |
| Client authentication and signature | `client_secret_basic`, `RS256` |

The discovery document and JWK endpoint were readable; the latter exposed RSA/RS256 signature keys at verification time. Do not hardcode today’s key IDs: the server needs trusted fixed-source key loading, expiration and rotation. Keep the Google client secret in private runtime configuration only; no client secret, ID token, code, identifying claim or test-customer details in GitHub or HTTP logs.

## Activation order

1. Create a dedicated test OAuth registration with the exact validated callback. Follow Google's own domain and consent requirements; if the shared Render hostname is refused, stop and use a domain the owner can verify, not a lookalike or wildcard.
2. Add a separately typed Sandbox buyer directory and storage. The review branch's Live directory intentionally rejects Sandbox customers; do not loosen it and do not reuse Live session/signing keys. A known synthetic Sandbox customer is the only association for the pilot; no automatic profile or customer creation.
3. Mount the sign-in routes behind the existing same-origin public HTTPS test ingress, authenticate the hop to the private service, preserve callback no-store/no-referrer, and redact callback queries and cookies from logs. No public Stripe production endpoints.
4. With an authorized tester and no charge, prove actual Google sign-in, valid mapped Sandbox customer, session expiry/revocation, callback replay rejection, and no automatic Checkout creation. Then attach the authenticated session to the existing Sandbox Checkout path, using fresh least-privilege Sandbox authorization if needed.
5. Preserve redacted HTTP status and pass/fail evidence only. Disconnect the pilot on failure, preserve the earlier webhook evidence, and do not change Stripe Live or create paid infrastructure.

Sources: [Google discovery](https://accounts.google.com/.well-known/openid-configuration), [OAuth client setup](https://support.google.com/cloud/answer/15549257), [Google OpenID Connect](https://developers.google.com/identity/openid-connect/openid-connect), [Render private services](https://render.com/docs/private-services).
