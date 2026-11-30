# Defensive Sandbox HTTP listener rehearsal

Optional standard-library boundary for the two fixed POST routes and existing
capture/inbox WSGI apps. It rejects duplicate headers, non-exact route/host,
noncanonical or missing Content-Length, non-identity framing/encoding, and
forwarding headers before WSGI. A request body is bounded and held in memory
only. Responses have no body and connection reuse is disabled. No request or
error logging. A monotonic absolute deadline bounds socket handshake/read/write
and the wait for acknowledgement. Two fixed application workers are allowed;
a running application may finish after the client deadline but cannot send an
ACK on the closed connection. Retry remains idempotent. No Internet server
is started by importing this module.

Direct private IPv4 TLS 1.2+ requires static owner-only certificate/key files and
a verified SHA-256 certificate fingerprint at startup. Clients still need an
independently trusted CA and verified hostname. Private TLS mode cannot bind
a wildcard or public IPv4 address. The only plaintext mode is explicitly
authorized on 127.0.0.1 for a separately trusted local TLS edge that prevents
bypass, strips all forwarding headers and any inbound proof header, then injects
its privately held random opaque 256-bit edge proof. The listener keeps only the
proof digest and strips the header before WSGI. Never bind this mode publicly, infer
HTTPS from Render headers, or claim edge trust based on same region. A Render
service expecting public managed termination and an app port on 0.0.0.0 cannot
use this plaintext option without a separately reviewed on-host trusted proxy
or another verified, non-bypassable transport boundary. Do not deploy solely
from this rehearsal.

Tested two separate real TLS listeners on loopback with Sandbox signatures,
pinned receiver, retries, and a synthetic SQLite commit fault. No hosted
ingress, provider, traffic, availability or operational cost verified.
