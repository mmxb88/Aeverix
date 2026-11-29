# AEVRIX 0.0.29 — first five minutes

Public MCP core (MIT distribution documented in the repository), local stdio; Professional is separate and not available for purchase. No hosted execution endpoint. Use a supported Node.js LTS release and a compatible local MCP client.

## Install the exact release

In a new project directory:

```sh
npm init -y
npm install --ignore-scripts --save-exact aeverix-mcp@0.0.29
```

The repository records the public 0.0.29 archive SHA-256 as `8d5826af0e915e0c45b8492dcbf86fcfa3286a0f68bf38e9e8e889734ca09d8f`. The `next` tag was recorded as 0.0.29 and `latest` as 0.0.9 in the launch evidence. Pin the version; tags may change. Windows x64 and macOS ARM64 binaries were cross-built; local runtime evidence is Linux x64. See [npm](https://www.npmjs.com/package/aeverix-mcp/v/0.0.29) and [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.mmxb88%2Faeverix/versions/0.0.29).

For Claude Desktop or VS Code, use the local stdio configuration in the root README, with an absolute launcher path. The default host configuration denies `emit`. Static checking does not require the grant. Add `--allow-emit` to the host's launcher arguments only for trusted programs. Do not let an agent decide its own permissions.

## Examples (tool name followed by JSON arguments)

**Inspect a program without executing it:** `aevrix_check`

```json
{"code":"emit 1/0;"}
```

Returns required permission `emit`; does not divide by zero or prove runtime success.

**Run a trusted known-answer program:** `aevrix_run` (host grant required)

```json
{"code":"emit 6 * 7;","engine":"auto"}
```

Returns `42` followed by a newline. The optional planner selects reference or bytecode from syntax; it is not a measured speedup guarantee.

**Return exact typed data:** `aevrix_run` (host grant required)

```json
{"code":"emit 9223372036854775807; emit ints(10,20,30); emit true;","engine":"auto","format":"structured"}
```

Inspect `structuredContent.values`: int64 as a decimal string, integer list as decimal strings, boolean as a JSON boolean. Convert int strings to BigInt in JavaScript, not Number. Text content carries equivalent JSON.

**Run a bounded batch:** `aevrix_batch` (host grant required)

```json
{"jobs":[{"code":"emit 6 * 7;"},{"code":"emit 1; assert false;"}]}
```

The first result has Base64 output `NDIK` (`42\n`). The second reports `assertion failed` and no output. Check each item: the batch call itself can succeed while an item fails. Do not treat logical limits as OS-level isolation.

## Run the known-answer smoke

Copy the accompanying `verify-mcp.cjs` into the project directory and run:

```sh
node verify-mcp.cjs
```

Optionally provide the absolute launcher path as the first argument. It starts two independent local stdio sessions, tests both denied and explicitly granted output, and exits on a failed assertion. It contains no third-party dependencies and makes no network calls itself. It is a smoke test, not full MCP conformance, security certification or a benchmark. It was tested on the retained private 0.0.29 npm artifact; the launch evidence reports the same executable and launcher in the public release. Public registry access was unavailable during this quickstart validation, so a fresh public install with this script remains to be run externally.
