# Webhook ingress: closed, single-fixture rehearsal adapter

This is a private review candidate, not a deployed route or an entry point to run against Live credentials. Base `c9f53228610c93245ae2aa478e015c1a53bce43b`. The local source blobs for the previous Sandbox handler, candidate Live relay and private listener were verified against this GitHub base. The Sandbox handler defaults are unchanged. Its existing bounded raw-byte adapter adds an optional exact route and a denylist extension, reused by the fixture-only Live-format rehearsal.

The new mount requires the exact review relay for the official edge host, one SHA-256 of a synthetic body and an explicit expiry within 15 minutes. Other bodies do not reach the private service; the receiver is responsible for checking the fixture signature. Checkout, licence, download and the Sandbox webhook stay closed on this mount. No provider API credentials, Stripe writes or auto-start behavior are added. The WSGI scheme is supplied by the trusted test listener, never inferred from a caller forwarding header.

Reproduce from this directory (Linux, Python 3.12.14, pinned cryptography 46.0.4):

```sh
python -B -m unittest -v test_live_ingress_rehearsal.IngressRehearsalTests test_sandbox_render_edge
python -B -m unittest discover -v
```

Six new tests use an actual external-side HTTPS socket on loopback and the actual pinned private TLS relay and private SQLite inbox. Two valid sends return 204 and yield one durable receipt. A wrong signature returns 400; a different but signed fixture is refused with 403; a caller-supplied relay credential returns 400. A stopped private listener and an expired lease return 503 without acknowledgment or receipt. Checkout and other delivery routes stay closed. Three existing Sandbox handler tests also passed; all **467** tests passed in **64.522 seconds**. Full log SHA-256: `87e552a03a0e4c0f1027a48c8e7691259600f7edd775a7ffdd2680f348bce8b1`.

The hosted Render shells proved the real edge-to-private network, but not the public ingress calling this adapter. The public service remains on the closed deployment. For the next rehearsal, stage an isolated Render boot entry point with the actual managed HTTPS boundary, no Live keys, one synthetic receipt, a separate temporary inbox, and the verified closed rollback. No purchase or production sales activation is implied.
