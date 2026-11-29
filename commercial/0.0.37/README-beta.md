# AEVRIX Professional — private beta server reconstruction

Private evaluation only. The original Professional 0.1.3-pre files and archive are unchanged. New Python server/beta.py is a loopback-only integration prototype, not the original Go server and not an internet-facing payment backend. No Stripe credentials, usable invitations, signing keys or customer records are bundled. Evidence is supplied by a trusted server-side lookup callback; the test suite uses synthetic evidence exclusively. No live mode, checkout or deployment. The original client remains an offline cooperative gate, not DRM.

Run in the extracted folder with Python 3.10+ and cryptography 46.0.4:

    python -m unittest -v

51 test methods passed locally, including 46 original methods and five new methods with multiple subtests. New tests exercise the actual original activation client, signed license, byte-exact download of the private original archive, nine synthetic advisor trials via subprocess, invalid license refusal, refunded payment refusal despite an unexpired license, evidence identity/status/freshness, wrong invitation, malformed request, Origin/Host checks, configuration digest and backend failures. The archive digest pinned in tests is computed from the original copy; operators must independently pin the expected digest, not trust downloaded metadata. Server is single-threaded and loopback-only with basic socket timeout, not a hardened public service. No direct Stripe adapter, persistent identity system, webhook handling, TLS, revocation service, or live commercial acceptance. Future work: trusted test API adapter, exact invoice-line and charge/refund/dispute verification; real sandbox acceptance before considering production. Never expose the beta server on Render directly.
