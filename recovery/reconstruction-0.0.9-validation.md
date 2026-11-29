# Reconstruction 0.0.9 — offline MCP package candidate

Source archive: 44 files, 53360 bytes, CRC verified, SHA-256 0d5d7440094902dccaa72a8387e4ad4e07ab240b534c30ebcdc7234a23c8b30b.
npm tarball: aeverix-mcp-0.0.9.tgz, 6426427 bytes, SHA-256 dc411ebfcb2433251495592da3723559c2f4283f1cb45692420487c2a9608b52. Both supplied separately; GitHub binary transfer not confirmed.

Go 1.23.2, Node 22.16.0, npm 10.9.2, Linux amd64. Go race tests and vet passed. Added MCP argument schema enforcement and valid JSON non-object rejection. Offline npm pack/install, no runtime dependencies, three bundled native MCP executables, per-platform checksum-verifying launcher. 46 independent subprocess JSON-RPC integration assertions passed from a fresh npm install (two legacy protocol revisions and unsupported-version negotiation; four execution engines, notification silence, tool schema, execution/validation errors, tamper rejection). Initial in-place test modification hit ETXTBSY; replaced binary atomically inside disposable test installation and reran successfully. No SDK certification: npm lookup failed with EAI_AGAIN. Windows/macOS cross-built only. Modern stateless protocol not implemented. Full WASI/C99 parity not rerun in this release.

Candidate namespace io.github.mmxb88/aeverix and npm name aeverix-mcp are not reserved. Registry metadata references the 2025-12-11 schema, not remotely validated. No authenticated npm or registry publication. Draft package metadata UNLICENSED pending confirmation of public core licensing; no public redistribution implied. No workflow, deployment or live Stripe action.

Verified local-file blob IDs for metadata and package tooling saved under recovery/reconstruction-0.0.9/:
- recovery/reconstruction-0.0.9/server.json: b185f4f4bba2aef8d2b5ce1f68d0543b0d2767c0
- recovery/reconstruction-0.0.9/npm/package.json: 840c224f8b5ad96947db19920c94833c9a01c9e2
- recovery/reconstruction-0.0.9/npm/launcher.cjs: d9b3ede72133b26b67476354b4462c46d84af9e0
- recovery/reconstruction-0.0.9/scripts/package_mcp.py: 6ea21e67e749272dbf41e9d5f05425a1af00859b
These are components, not a complete buildable source tree. Use supplied source archive.
