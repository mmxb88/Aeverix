# Private Sandbox claim HTTPS boundary — candidate

An isolated WSGI application with no public listener, Stripe writes or customer account service. Construct ClaimEndpoint with the trusted Claims grant directory, Inbox, audited Invitations registry opened against a trusted checkpoint, restricted Sandbox GET adapter, fixed price/product, and exact expected Host. The caller must independently verify ownership and securely transmit the claim capability beforehand. Do not put secrets in URLs, environment dumps, shell history or logs.

POST /v1/claim only, with no body or query, and Authorization: Bearer <claim-capability>. Trusted ingress supplies the verified HTTPS scheme; forwarded headers do not establish trust. The application rejects visible cookie, Origin, range, encoding/framing and license headers. Successful response is JSON containing the existing invitation token, with no-store, no-cache and no-referrer headers. It deliberately does not implement browser cross-origin flows.

- 200: receipt, claim secret, expiry, current payment and audited issuance verified; invitation returned. Retrying within the grant lifetime returns the same token.
- 403: denied capability, receipt, payment or invitation state. Empty body, no identity or failure detail.
- 400 / 404 / 405: malformed request / unsupported path / method.
- 429: admission window exhausted.
- 503: concurrent capacity or backend failure; retry later with the same capability. Empty body.

Default single-process admission budget: 30 attempts per 60 seconds, including invalid authorization, with two in-flight claims. This is a global bounded in-memory throttle, not distributed rate limiting or per-client fairness; anonymous attempts can exhaust it. Upstream connection/request timeouts, rate/abuse protection, duplicate-header/raw-target/framing rejection and secret redaction are mandatory before external deployment. WSGI sees only normalized headers. Response and request authorization must not be logged or cached by proxies. Use persistent private storage, one worker process, controlled checkpoints and operator-approved Sandbox provisioning. The test WSGI server is not production ingress.

Receipt and claim paths do not independently establish ownership; an operator-approved grant remains necessary. Delivery is repeatable, not a one-time claim or exactly-once network response. Already issued tokens must still pass the separate gateway's current entitlement checks. Grant custody, authenticated provisioning, durable customer workflow, renewal and Live mode remain release gates.

## Validation

Local isolated source subset: python -W error::ResourceWarning -m unittest discover -v. 53 tests in 1.926s, OK, exit 0, no skips. 42 existing automation tests plus 11 new HTTP claim tests. New tests exercise valid repeat claim, missing/unpaid receipt, wrong secret with no Stripe reads, scheme/host/path/method rejection, no-body/query/cookie policy, expiry/refund/revocation, retry after backend and audit failure, admission limit/reset, semaphore limits, construction bounds and actual verified loopback TLS. TLS uses an ephemeral EC certificate with IP SAN, explicit CA trust and hostname verification; two valid POSTs return identical invitations, invalid secret returns empty 403 and one invite audit record exists. Stripe responses are replayed offline.

Exact tested new Git blobs:
- server/claim_http.py: 205b76aade1eb98c9f354df07e048aa3fc0b986b
- test_claim_http.py: 288aedcadf91c10192ad3666f08cc74391d3c9a8

Prior parent 172 tests were not rerun in this step. Expected combined suite 225. No external Stripe calls, real credentials, public deployment, payment or additional spending.
