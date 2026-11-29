# Commercial 0.0.39 — source integration and operational release gates

Source review for integrating the private sandbox candidate into main. The prior full-regression report records 160 passing tests; this review does not rerun them. Main advanced from d8cbfbb3187af51b722398308f98d2022d783d23 to abc2efe07c20ba92ca91465f359e29acc74e2469 with README-only changes about Stripe. The candidate runtime, fixtures, original archive and tests remain byte-identical to a7a1b111b023a81d3d87509aec5b0eb238c8637c; preserve both histories. This does not authorize deployment or payments.

## Scope and controls

- Audit: authenticated HMAC chain, transactionally recorded invitation mutations and authorization. The chain is not immutable storage; a privileged writer with the audit key can forge it. Direct edits to invitation table state are not independently authenticated by this chain. Restrict database access to the service/operator and independently reconcile customer state. Treat suspected database or key compromise as an incident, not as a routine restart.
- Rollback: external checkpoint detects truncation through its trusted prefix only, not events after the latest checkpoint. Use independently controlled storage and verify monotonic freshness on restart. Never silently create a replacement checkpoint from a suspect database.
- Capacity: 9,000 ordinary rows and 1,000 reserved revocations. Alert before 8,000, plan maintenance and preserve history. Logical reserve is not physical disk reserve; actual retention/rollover procedure and storage exhaustion response must be rehearsed. No automated rotation.
- Deployment: existing loopback launcher intentionally cannot serve audited registries. Hosted WSGI wiring, trusted TLS ingress, raw request framing controls, durable private storage, least privilege, bounded telemetry and external abuse protection must be demonstrated. No production service is created by this source integration.
- Payments: current commercial runtime explicitly rejects live mode and enforces sandbox amount/currency. The prior direct Stripe test is for 0.0.36 initial checkout, not direct hosted renewal of 0.0.39. Live-mode handling, customer onboarding and applicable tax/legal obligations require separate work and explicit approval.
- Licenses: online authorization checked for delivery, offline signed licenses may remain valid until expiry; no claim of DRM or immediate offline revocation.

## Required evidence before hosted commercial release

| Gate | Status |
| --- | --- |
| Complete local regression and original archive integrity | Recorded in full-regression report |
| Integrate current main without changing validated runtime | Verify Git tree after integration |
| Independent checkpoint storage, freshness and restart rehearsal | Pending |
| Durable private storage, full-disk stop and recovery rehearsal | Pending |
| Hosted WSGI / TLS ingress and abuse control | Pending |
| Hosted initial/renewal/refund/revocation acceptance in Sandbox | Pending |
| Live payment implementation, terms, applicable taxes and explicit authorization | Pending |

Source integration into a versioned private directory is distinct from deployment. Keep 0.0.38 and public MCP/site unchanged. No production readiness or security certification claim.
