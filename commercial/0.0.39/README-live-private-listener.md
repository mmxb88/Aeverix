# AEVRIX Professional — private TLS start, Checkout closed

The review-only command is `python -B -m server.live_private_start`. It binds port
10044 only on the single private IPv4 resolved from the exact Render discovery
hostname after the production state validator succeeds. It is not the public
edge start command. DNS is resolved on every start, with no fixed address or
wildcard fallback. A missing, ambiguous or nonprivate answer is refused; the
OS must allow binding the resolved local address.

The private service needs the isolated Live environment validated by
`live_render_runtime`, complete SQLite initialization, the private certificate
and key as Render secret files `/etc/secrets/aevrix-live-relay.pem` and
`/etc/secrets/aevrix-live-relay.key`, their DER certificate fingerprint in
`AEVRIX_PRIVATE_TLS_DER_SHA256`, the exact discovery hostname in
Render-injected `RENDER_DISCOVERY_SERVICE`, and a separate relay grant in
`AEVRIX_PRIVATE_WEBHOOK_RELAY_GRANT`. The certificate must name the actual
private relay host and the edge must validate its pinned PEM separately.
Do not send either secret to GitHub or the browser-facing site.

This mounts the signed Stripe receipt route only. A successful request
requires private TLS, the relay grant, canonical framing, and the Live
Stripe signature. Checkout, sign-in and downloads are not mounted. No Stripe
operation is initiated by this listener. A startup refusal is not an
instruction to relax the state, mode, TLS, or configuration checks.

Do not deploy this command on the current Sandbox instance or attach the
Live secret group to it. Preserve its rollback settings and disk. Close and
isolate the Sandbox workload before enabling a separate Live runtime. Leave
the HTTPS edge checkout-closed until hosted relay and delivery are verified.

Linux validation: 447/447 local tests including four new groups, with actual private TLS loopback and no Stripe/Google requests. Authenticated receipt persists once even with retries, failed database writes never receive an acknowledgement, wrong relay and Sandbox signatures are refused, no public bind and partial startup exits 3. Log SHA-256 7b6798815861487f22ed37c7e8a4ff0ee1717c315fbff2ee54b63ea5565db159. Hosted behavior and credential permissions remain unverified.

## Render discovery verification

Read-only probe on the existing private Render instance returned
`AEVRIX_DNS_RESULT 1 1 1 1`: exact configured discovery name, one IPv4, private,
and one match in the local hostname addresses. No IP address or secret was
reported. No service restart, production listener, Stripe call or live traffic
was exercised. Linux rehearsal separately verified that two consecutive starts
resolve two different simulated private addresses and that ambiguous and
nonprivate responses are refused. 449/449 tests in 56.381 seconds, suite log
SHA-256 2ce1be2a3d8ee635ea6df46cbb57b3cccd3780b1eec464672b2ab63b4640bdd7.
See [Render private networking](https://render.com/docs/private-network).
