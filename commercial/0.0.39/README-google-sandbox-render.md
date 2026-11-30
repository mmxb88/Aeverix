# Reversible Render mount for the Google Sandbox sign-in candidate

The two isolated entry points require the exact Render identities, a
fixed UTC deadline no more than 30 minutes ahead, dedicated private TLS
material and a separate relay grant. The private listener exits after the
lease (bounded by any request already being handled); the public edge
stops passing sign-in traffic at expiry. Health remains available in the
running edge and the old Stripe webhook path is kept disarmed. A restart
does not extend the lease; explicit rollback to the previous start
command is still required. Nothing creates or changes a payment.

Do not let real OAuth codes reach this candidate on Render yet. The
application does not log raw request targets or credentials, but Render
documents that its HTTP request logs can include the requested URL.
Prove the edge's behavior with an inert marker and review external log
streams, or implement and verify a body-based provider response before
using a real code. Keep temporary variables and certificates out of
GitHub. Deploy only to the existing Sandbox pair.

[Render logging reference](https://render.com/docs/logging#http-request-logs).

Full local suite: 409 passed (40.818 s), including three new launch tests.
Log SHA-256: `24784a2df441e06c7cebc18512b4d913a50da5221ae91a8e2c845848566fb14f`.
