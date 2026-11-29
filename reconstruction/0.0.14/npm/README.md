# AEVRIX reconstruction 0.0.10 — MCP package candidate

Local stdio server; Node 18+ launcher selects the bundled native binary and verifies its checksum. No runtime npm dependencies, network calls or automatic downloads. Linux x64 tested; Windows x64 and macOS ARM64 cross-built, not run. Not the original AEVRIX distribution. No complete security sandbox. Package name and namespace are proposed, not reserved. This is an unpublished evaluation artifact; public licensing and account ownership must be confirmed before publication.

For local use: install the supplied tarball with `npm install --offline --ignore-scripts ./aeverix-mcp-0.0.10.tgz` and configure the client to launch the installed executable `node_modules/.bin/aeverix-mcp` (or its Windows command wrapper). MCP legacy sessions 2025-06-18 and 2025-11-25; no claim of modern stateless protocol support.

Private candidate 0.0.14 adds `aevrix_check` for static analysis; execution permissions are not enforced by analysis.
