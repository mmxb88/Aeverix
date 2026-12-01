# AEVRIX delivery-only operator pilot

This candidate is off by default. It does not open public sales or create a
Checkout. It is only for the previously admitted, server-verified operator
pilot on the existing infrastructure.

| Tier | Explicit selection | Routes exposed |
|---|---|---|
| Public edge | `AEVRIX_LIVE_EDGE_MODE=delivery-operator-pilot` | Existing Stripe webhook, sign-in and exact return pages, plus authenticated license/download. Checkout remains closed. |
| Private identity listener | `AEVRIX_PRIVATE_PILOT_DELIVERY=1` | Requires the existing pinned pilot identity application; forwards only allowed identity/license/download requests. Checkout remains closed. |

The explicit scope does not permit adding a buyer, modifying tax settings,
reopening or recreating a pilot session, or making a real payment to test.
Neither a browser return nor an absent payment receipt grants entitlement.
The existing delivery engine still independently checks binding, provider
payment, the applicable durable event, and the original identity before issue.
Browser downloads still check the pinned archive digest.

Before any production change, verify both exact baseline deploys and take a
rollback snapshot of configuration without secrets. Apply private first, verify
the webhook remains operational and an unmatched route fails closed; then
apply the edge. Verify unopened checkout, guest/foreign identity refusals,
and that the known unpaid operator cannot get a licence or ZIP. Never seed paid
fixtures in production. Reverse the edge first, then the private flag/deploy, if
a check fails. Completion of this operator drill is not a public launch.

Local verification: 18 Python tests passed in 16.251 seconds, using fixture payments and loopback only. No provider or production traffic.
