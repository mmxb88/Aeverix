# AEVRIX 0.0.29 — publication handoff (private)

This is a reconstructed local stdio MCP server, not the original engine or a remote hosted service. The public 0.0.9 MIT publication is recorded in the repository history; its current registry status could not be independently retrieved in this session. Do not advertise 0.0.29 as public until verified.

## Offline build and acceptance

```sh
go test -count=1 -race ./...
go vet ./...
python3 scripts/package_mcp.py --out dist
python3 scripts/publication_preflight.py dist/aeverix-mcp-0.0.29.tgz
python3 tests/mcp_package_smoke.py dist/aeverix-mcp-0.0.29.tgz
python3 tests/publication_preflight_smoke.py dist/aeverix-mcp-0.0.29.tgz
```

The preflight checks the exact eight-file archive allowlist, no lifecycle scripts or npm dependencies, consistent metadata, binary architecture and SHA-256, and the Go notices. It does not certify the official JSON Schema, license completeness or runtime security. No credentials are needed. Linux runtime tested; Windows amd64 and macOS arm64 are cross-builds only. The npm package excludes Professional, Stripe, source recovery and site assets.

## Release gates (owner-controlled)

1. Confirm redistribution terms for the **new** MCP core release. Prior MIT release is not evidence of a blanket grant for all new private code. The owner must approve the license and complete notices (including linked code); the candidate deliberately uses `private: true` and `UNLICENSED`. After approval update metadata, add the appropriate license file to the allowlist, update the preflight policy, rebuild and repeat all relevant tests. Do not publish this private tarball.
2. In an authorized connected terminal, check `npm whoami`, `npm owner ls aeverix-mcp`, `npm view aeverix-mcp versions --json` and the registry's exact server/version endpoint. Verify 0.0.29 is unused and account has permission. Never put credentials in files, chat or logs. If a version exists, use a fresh version instead of overwriting.
3. Obtain the official publisher from its release channel; validate `server.json` with `mcp-publisher validate server.json`. Test the approved artifact with the official MCP SDK and supported client. These steps are not fulfilled by the offline audit.
4. Only after approval and validation: use `npm publish <approved-tarball> --access public --tag next` from the authorized account. Verify public download and integrity against the approved artifact. Login via `mcp-publisher login github` using the authorized `mmxb88` identity, then `mcp-publisher publish server.json`. Verify the exact version and package through the Registry API and run a fresh public install. `next` avoids changing npm's default `latest` tag until acceptance; decide promotion separately. Registry discovery behavior is independent of npm tags.
5. Only after successful external confirmation, update the public README/site installation links. Keep Professional separate. Do not expose checkout before authenticated licensing and protected delivery are verified.

Official instructions: https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/quickstart.mdx ; https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/server-json/official-registry-requirements.md ; https://github.com/modelcontextprotocol/registry/blob/main/docs/reference/cli/commands.md . No automatic publishing workflow is installed.
