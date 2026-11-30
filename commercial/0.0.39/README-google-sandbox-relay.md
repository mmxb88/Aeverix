# Google Sandbox sign-in relay (candidate)

The public test ingress forwards only the four identity routes over HTTPS
to the exact private Render service on port 10043. The private TLS
certificate is independently configured and the caller cannot send or
override the relay authorization grant. The private adapter rejects
calls without that grant and applies the same host, method, path and size
checks. The edge passes only tightly scoped redirects and host-only
session cookies. No Stripe, Checkout, license or download route is
included in this component.

Before arming on Render: mount on the existing HTTPS test ingress without
replacing the fail-closed webhook route; confirm raw framing validation
and suppression of the callback query and cookie values in every logging
layer; launch the isolated private listener from a verified artifact
with a short-lived TLS certificate for the internal hostname and an
independent grant; verify disabled routes, then test with the authorized
Google account; remove temporary credentials and restore the original
edge after the attempt. No production setting or secret belongs here.

Tests use a real authenticated loopback TLS hop with a fake identity
backend. A hosted deployment and a real Google sign-in are not yet proven.

Local suite: 406 passed (37.768 s), including three new relay tests.
Log SHA-256: `ef534cff023b6a0453a0a070ab12e066065fa6639aab3ea2ba948dd961b4b948`.
