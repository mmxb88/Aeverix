# AEVRIX Professional: signed relay to licence delivery

Code baseline: `94780f47d313821af5728e03a13c5b2a44ca501d`, private
`commercial/review-oidc-signin`. The 156 Python, ZIP and dependency files from
the baseline commercial tree were matched by Git blob hash before execution.
The only added executable source is the test. No deployment was made.

## Local test, synthetic providers

From `commercial/0.0.39`, use Python 3.12 and the exact versions in
`requirements.txt`:

    python -B -m unittest -v test_live_relay_delivery
    python -B -m unittest discover -v

The test joins the existing webhook relay, actual private TLS listener and
browser licence/download entry points against **one SQLite receipt database**.
The relay ingress WSGI adapter is invoked in-process, relay-to-receiver and
browser-to-delivery use real TLS on loopback. The provider pay evidence and
signed OIDC identity are fixtures, not calls to Stripe or Google.

- No prior receipt: the authenticated licence request is refused.
- An event with the Sandbox signature does not create a Live-format receipt.
- Two deliveries of the same correctly signed synthetic invoice return 204 and
  create exactly one receipt. Two licence requests return the same signed
  licence and one persisted delivery.
- The downloaded archive matches the pinned SHA-256. Disabling the buyer
  immediately denies further downloads (401). Checkout remains unavailable.
- Linux, Python 3.12.14, cryptography 46.0.4: 460 tests passed in 57.392 s.
  SHA-256 of the full local log:
  `ee160b62237e90c207ec7b20f8013b6e0480b7ed6428a5b10118faab7e75f171`.

## Hosted checks on unchanged Render services

From the existing public-edge service Shell, the Sandbox private DNS resolved
and GET /healthz on its internal service port returned 204. From the same Shell,
the public edge app itself returned /healthz 200, POST /v1/live/checkout 503,
and POST /v1/stripe/live/webhook 503, using the canonical Host and HTTPS marker
for the local application probe. These are in-host application HTTP responses,
not end-to-end tests of public HTTPS or Stripe delivery. The separate Render
deployment lookup confirmed the original Sandbox commit 3438ae43e812 active.

No Render configuration or persistent file was changed by these checks. No
Stripe API calls, real payments or sales activation were made. The previous
hosted authenticated Stripe read proof is separate:
[PROOF-RENDER-LIVE-READ-ROUNDTRIP.md](PROOF-RENDER-LIVE-READ-ROUNDTRIP.md).

## Production gates still open

1. Commission the private TLS relay on Render with independent credentials and
   isolated state, then verify the real edge-to-private TLS handoff. Keep the
   Sandbox intact until its use for the cutover is explicitly coordinated.
2. Verify delivery of a real provider event, without using a real charge as
   a test. Keep the Stripe signing secret on the receiver only. The closed
   deployment currently has no verified Live webhook intake.
3. Wire and verify the browser sign-in, licence and download routes over HTTPS
   before enabling Checkout. The current private webhook-only listener does not
   mount customer routes. A successful internal health check is not a launch
   signal.

References: [Render private networking](https://render.com/docs/private-network)
and [Stripe webhook delivery](https://docs.stripe.com/webhooks).
