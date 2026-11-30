# Live buyer identity directory — offline release candidate

A purchaser's email, Checkout return URL, customer ID or forwarded header
is not proof of ownership. This component accepts only a server-verified
sign-in under one pinned OpenID Connect issuer and audience. The private
database stores a keyed pseudonym of issuer + subject and the existing
customer ID; it never stores the identity provider subject, token or email.
A read from the trusted provider must confirm the exact Live customer and
matching server-owned binding marker before enrollment.

Use a private owner-only path. The production identity key is separate
from signing/audit keys and Sandbox; back it up securely with the mapping
before enrollment. Changing the key or configured issuer fails closed, so
an explicit planned migration is required. Disabled associations cannot be
claimed or assigned to another buyer. The mapping can feed the existing
Checkout binder, but does not create a Checkout, Stripe customer, license
or public identity session.

Do not use this as an OIDC token verifier. A separately reviewed integration
must verify signatures, issuer, audience, expiry and nonce, use TLS and a
single-use Authorization Code flow with PKCE, and maintain an authenticated
first-party session. Authorization Code flow requirements: the
[OIDC Core standard](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth)
and [OAuth security BCP](https://www.rfc-editor.org/rfc/rfc9700.html).
No identity provider was registered or contacted by these tests. This is
not public customer self-service and does not activate sales.
