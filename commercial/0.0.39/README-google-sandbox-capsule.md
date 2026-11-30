# Google Sandbox capsule and Render canary

Reproduce from review source commit `85e45178af54f63286f9257bdd267b15d7f3cc9b` plus the builder here:
`python -I -B build_google_sandbox_capsule.py /private/test/google-aevrix.pyz`.

Two builds matched byte-for-byte: 47,468 bytes, SHA-256
`803340fd61421e34c1e217212361080f13106018d3cac690b2f2b2aea6ada001`.
The ZIP was verified against a fixed list of 21 source files plus the
entry point and empty package marker. No credentials, config, archives,
or test data are included. The isolated `--selftest` imported the
candidate without opening a port or contacting a provider.

The 411-test suite belongs to the underlying source commit. This packaging
step adds the independent isolated import check, not new integration tests.

At approximately 04:53 UTC on November 30, a fictitious, query-free
form POST to the existing Render Sandbox callback returned 404 from the
existing inactive edge. Private Render Shell reached the route when the
cloud terminal timed out. The marker was absent from the available
app/edge logs, but zero matching request-log records were available.
This does not establish logging behavior once the new runtime is active.

No Render service was redeployed or reconfigured. The next preflight is
mounting this pinned capsule with mock-only inputs on the existing
Sandbox pair, proving private reachability and repeating the body canary
against the active candidate before opening a window for a real tester.
