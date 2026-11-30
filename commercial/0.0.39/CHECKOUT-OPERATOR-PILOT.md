# AEVRIX Checkout operator pilot

This candidate is not a public launch. The deployed branch and modes are unchanged.
No Stripe writes or payment are needed to authorize the Google account alone.

1. Update the private service code before saving new environment settings.
   For the identity-only phase use its exact production service plus
   `AEVRIX_PRIVATE_PILOT_IDENTITY_ONLY=1` and `AEVRIX_PRIVATE_PILOT_GMAIL` set
   privately to the operator's confirmed lowercase Gmail address. Keep the public
   edge in `webhook-and-identity`. Do not commit an email, private secret or live
   session URL. The signed verified Gmail claim only bootstraps the initial
   admission. The mounted buyer directory pins the HMAC pseudonym of one
   Google subject. A different subject cannot take over after restart.
2. Ask the operator to complete a fresh Google login using the existing
   production sign-in URL. Verify the callback, authenticated status and the
   identity-only state. Verify Checkout is closed and webhook has no regression.
3. Only after the restricted Stripe key is installed securely on the private
   service, configure the one-buyer `AEVRIX_LIVE_CHECKOUT_PILOT` with either an
   exact pinned principal or `AEVRIX_LIVE_CHECKOUT_PILOT_GOOGLE_EMAIL`, but not
   both. Keep the read key separate. The edge must be explicitly switched to
   `checkout-operator-pilot` using the startup hash of the reviewed code.
   Verify one correctly bound, unpaid session; never enter a card or submit a
   payment for this test. Keep Checkout links out of logs and public messages.
4. Public sales, buyer markets and license delivery are separate release gates.
   This pilot does not authorize or expose them.

Test evidence: signed OAuth claim fixture, real loopback TLS with synthetic
provider responses, local SQLite. No real Google/Stripe provider call from the tests.
