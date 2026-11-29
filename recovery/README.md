# Recovery inventory

Partial recovery, not a buildable distribution. No GitHub Actions files or private payment configuration are included.

## Original Stripe module metadata

`stripe-metadata/go.mod` and `go.sum` come from the locally saved workflow artifact 15259196912. They preserve the original module name and Stripe SDK v87.0.0; the root Go module is missing, so do not attempt to deploy them as a working server.

## Archived Go source fragments

The following files were copied from previously retrieved GitHub contents at historical commit 5706727a9c99a8b31e8b7acf1409cfa95ff10205; their Git blob IDs match the originals:
- `recovery/legacy-go/billing/beta_server.go`: `3ee9fa6e4d228f974a13b5a0ec84bdc06897eca0`
- `recovery/legacy-go/billing/beta_server_test.go`: `3a909b8cb83f74e06b757dd0d3e3355805ecb365`
- `recovery/legacy-go/integrations/stripe/cmd/aevrix-beta/main.go`: `dfd7fe12e8aec2a3c7ce4838b52e3e03a4f751af`

These fragments predate the final server integration. They are not a substitute for the original Git history, complete engine, final server, or installers. Keep them separate until a verified full snapshot is recovered. No automatic deployment.

## Local validation

The restored Professional ZIP passed archive CRC checks, SHA-256 verification and 46 Python unit tests locally. The Go fragments have not been compiled as a complete server.
