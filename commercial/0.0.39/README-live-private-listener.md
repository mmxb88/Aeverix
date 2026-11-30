# AEVRIX Professional — private TLS start, Checkout closed

The review-only command is `python -B -m server.live_private_start`. It binds port
10044 only on an explicit private IPv4 address, and only for the exact Render
private service after the production state validator succeeds. It is not the
public edge start command. Before deployment, verify the correct private bind
address is stable or obtainable reliably on every replacement instance; the
Linux rehearsal does not establish this property for Render.

The private service needs the isolated Live environment validated by
`live_render_runtime`, complete SQLite initialization, the private certificate
and key as Render secret files `/etc/secrets/aevrix-live-relay.pem` and
`/etc/secrets/aevrix-live-relay.key`, their DER certificate fingerprint in
`AEVRIX_PRIVATE_TLS_DER_SHA256`, the private bind address in
`AEVRIX_PRIVATE_BIND_IPV4`, and a separate relay grant in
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
