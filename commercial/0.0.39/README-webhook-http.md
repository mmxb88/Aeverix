# Sandbox webhook HTTPS boundary — candidate

This is an isolated WSGI application, not a running service. Construct WebhookEndpoint(inbox, secret, host) with the existing explicitly provisioned private inbox, the Sandbox endpoint signing secret supplied from trusted secret storage, and the exact lowercase expected Host including port if applicable. Default two concurrent calls, configurable from one to four per process. Do not commit or log secrets. No direct calls to Stripe or invitation issuance on the HTTP path.

## Protocol

POST /v1/stripe/webhook only. Requires trusted WSGI HTTPS scheme, exact Host, no query or mount prefix, application/json (optional charset=utf-8), a single positive canonical Content-Length <= 262144 bytes, and bounded Stripe-Signature header. Reads the declared raw bytes once, checks actual returned length, and delegates to Inbox.receive without reserializing the JSON. No trust in forwarded headers.

- 204: queued after SQLite commit, duplicate, or authenticated unsupported event. Empty body.
- 400: invalid scheme/host, framing, signature, event or short read.
- 404 / 405: unsupported route / method.
- 413 / 415: oversized body / unsupported media type.
- 503: storage/capacity failure or concurrent work limit, retry later. Generic empty response, no raw event or exception detail.

The HTTP acknowledgment is a receipt, not successful payment verification or credential delivery. Existing fulfillment still requires a private trusted ownership plan and fresh Stripe evidence. No automatic worker or public customer flow.

## Ingress and operation

A trusted production HTTP server must enforce request-body/connection deadlines, raw target and duplicate-header rejection, framing and body limits before WSGI normalization; WSGI cannot reconstruct the original HTTP message. The application checks only headers visible to WSGI. Use verified TLS, bounded connections and upstream rate control. Never derive the TLS scheme from arbitrary forwarded headers. Use one process to maintain a single concurrency bound. The test WSGI server is not suitable for production. Monitor the inbox limit (10,000 rows) and require persistent private storage; the inbox is not a tamper-evident journal. No automated retention or consumer yet. Configure no public Stripe destination until the hosted Sandbox acceptance plan is reviewed and approved.

## Validation

Local Linux Python 3.13.5: python -m unittest -v test_webhook_http test_webhooks test_fulfillment. Actual result: 32 tests in 0.923s, OK, exit 0, zero skips. 11 new tests, 10 receipt tests and 11 fulfillment tests. Verified new Git blob hashes:
- server/webhook_http.py d11436780e67011d0f7cfc040aafa59a8aee4a1c
- test_webhook_http.py e264030feefa88cd114a19f1ae6ffad2bc9b5937

Tests cover commit-before-ack and duplicates after reopening, unsupported signed event, wrong host/scheme, forwarding spoof, route/method, ambiguous visible framing, body size/short read, media type, tampering and Live refusal, injected SQLite failure followed by successful retry, capacity/worker limits, configuration and real TLS 1.2+ loopback. TLS test uses an ephemeral test certificate with IP SAN, explicit client trust and hostname verification; two valid identical POSTs and one invalid signature yield 204/204/400 and one receipt. No external requests, actual Stripe credentials or hosted ingress. Prior 172 parent tests not rerun here; expected combined suite 204. No deployment or spending.
