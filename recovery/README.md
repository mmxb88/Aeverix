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

## Additional historical source fragments

Recovered verbatim from prior connector outputs and original commit construction in the project conversation. Blob IDs below identify the newly archived copies; an independent comparison with the suspended repository is unavailable. Do not treat these files as a complete or deployable billing module.

- `recovery/legacy-go/billing/beta_backend.go`: `46a0120d272186d71122bccdabe12908b8bf993c`
- `recovery/legacy-go/billing/invoice_evidence.go`: `79a96346cea7840159cf4b249b344d990e0851af`
- `recovery/legacy-go/integrations/stripe/test_lookup.go`: `291002b67a0a3eb90387af66e6b31476c7f6b449`
- `recovery/legacy-go/billing/beta_invitation.go`: `ce6fc474d4e4f1c229329c68eb06f6993879eb87`

## Native distributions recovery target

Original artifact reference: https://github.com/mmxb8/Aevrix/actions/runs/46115488309/artifacts/15251915005 (previous project record described six distributions and 30 executables; archive access currently returns 404). Request preservation/export from GitHub support; do not initiate any new Actions. No native binaries recovered in this step.

Rechecked original locally saved artifact 15259196912: both Stripe module metadata blob IDs match the archived copies. Python archive tested separately: 46 tests passed. No full Go compilation attempted.

## Protected delivery and invitation source fragments

Archived from prior GitHub commit construction recorded in the project conversation (PR #103 and #106/#107). These are historical text copies, not independently compared to the suspended repository. The missing billing types and license functions prevent a complete build. No new Go test run is claimed.

- `recovery/legacy-go/billing/delivery.go`: `d20c7fcb42b9440f413b5697f450c0fb04ed74ba`
- `recovery/legacy-go/billing/delivery_test.go`: `aa0eb51e6a59d985f57172f65082956f7ca9ffc3`
- `recovery/legacy-go/billing/beta_invitation_test.go`: `1540bf30ae5fdec4149a81969a5f81e0d9f9655e`
- `recovery/legacy-go/integrations/stripe/cmd/aevrix-invite/main.go`: `11caa868960168353e625cd4576e0f98f58058a0`

External retrieval attempts for the original site, registry and Go module proxy were inconclusive; no complete source obtained. Preserve local clones, `.git` objects and independent build artifacts before any reset or redeploy.

## License acceptance test recovery

Additional historical Go test files preserved from prior connector outputs and commit construction. The HTTP license test, if listed below, matches its original recorded blob ID; the other copies lack independent original blob comparisons. These tests depend on missing source functions and have not been executed in the restored repository.

- `recovery/legacy-go/billing/license_http_test.go`: `23cdcc3b5f245c20b55a1b80a1518c88f9d6247b`
- `recovery/legacy-go/integrations/stripe/sandbox_live_acceptance_test.go`: `35440c49f99e8c3f7e6bb82efad3691b0d88c65a`
- `recovery/legacy-go/integrations/stripe/cmd/aevrix-beta/archive_test.go`: `eca58964ec907ac9b68f5f2ee36b2aed472d520b`

The available local partial recovery archive contains Professional, Stripe module metadata and private sandbox configuration only; no complete engine or native distribution. The original licence implementation (`license.go`, `entitlement.go`, `license_http.go`) has not been retrieved. Do not replace it silently with a reconstruction.
