# Hosted sandbox — audited renewal rehearsal

Base 1893243ce6dc9a1774ad1b558e9e5a901826fba7. New test_hosted_renewal.py Git blob 0d952c6d8907698962e1d15cf11bc0da8d70ae61. No runtime change. Existing hosted.py, test_hosted.py and test_hosted_storage.py verified against preceding candidate Git hashes.

Local execution:
- python -m unittest -v test_hosted_renewal: 1 test in 0.610s, OK.
- env -u AEVRIX_STRIPE_TEST_KEY python -m unittest discover -v: 172 tests in 25.776s, OK, exit 0, no skips.

Real loopback TLS with test CA, original archive, actual remote client, hosted factory, Ed25519, SQLite and HMAC audit. Controlled wall clock and injected Stripe fixtures, not actual network GETs or an externally hosted service. Initial paid invoice activation and download; initial expiration (401 old invitation, locally refused expired license); operator rotation; different renewed invoice, payment intent and charge, synthetic subscription_cycle field, open invoice refused (403), then paid renewal and original archive delivery. Renewed license capped at 24h; partial refund refuses download (403), local revocation refuses activation (401). 27 injected reads and exact nine audit event/outcome rows. Existing downloaded archive and license files preserved on failure. The billing_reason field describes the fixture, not an independently enforced gate. The test does not establish automatic invitation rotation, remote removal of downloaded copies, instantaneous offline revocation or actual Stripe renewal. No real Stripe call, deployment, service creation or paid resources.

Before launch: prove hosted ingress and durable private storage, independent checkpoint operation, operational retention and real read-only Stripe Sandbox renewal against an actual test invoice. Live mode is still prohibited.
