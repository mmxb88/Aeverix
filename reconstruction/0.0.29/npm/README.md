# AEVRIX reconstruction 0.0.29 — private MCP release candidate

Local stdio server, checksum-verified bundled binaries, no runtime npm dependencies. Linux x64 tested; Windows x64/macOS ARM64 cross-built only. Supports 2025-06-18 and 2025-11-25 sessions, run/batch/check. Language output is denied by default. The trusted host may pass `--allow-emit` when launching the package. Requests cannot grant themselves this permission. The check tool remains available without the grant. Not a full security sandbox. Private UNLICENSED candidate; published 0.0.9 remains separate.

Private 0.0.20: `aevrix_run` and `aevrix_batch` accept optional `timeout_ms` (1..1000, default 1000). Batch shares its deadline. This is cooperative, not a hard OS limit; the stdio transport remains sequential.

Private 0.0.21 candidate: direct native/WASI CLI trace only; MCP tool contract unchanged. Linux local package install and 105 independent integration assertions passed; other hosts cross-built only. Not publicly released.

Private 0.0.22 candidate: native CLI/core static diagnostics and verified semicolon suggestions. No MCP schema change; no public publication.

Private 0.0.23 candidate: typed results in direct native/WASI CLI and Go API only; MCP tools remain unchanged. Offline npm regression passed. No public release.

Private 0.0.24: strict bounded JSON-RPC input, UTF-8/surrogate checks, duplicate-key rejection, exact envelope fields and IDs, and a 4 MiB response cap. Optional `aevrix_run` argument `format: "structured"` returns typed `structuredContent` plus equivalent JSON text; direct engines only, host grant still required for emit. Default text unchanged. Linux offline install and adversarial transport smoke passed. Other targets cross-built only; no official SDK certification or public release.

Private 0.0.25: SDK Python and Node native CLI adapters support typed results and cooperative deadlines (SDK source in reconstruction tree, not included in MCP npm package). MCP contract unchanged. Rust wire adapter draft, uncompiled. No public release.

Private 0.0.27: direct C99 compiler is in the source/portable distribution, not the MCP npm package. MCP contract unchanged; offline npm regression passed. No public release.

Private 0.0.28: optional `engine: "auto"` selects the reference engine for small programs and the bytecode engine for repeats, function declarations or at least 32 syntactic statements. Both text and structured formats supported; host permissions and existing defaults unchanged. No public release.

Private 0.0.29: publication readiness only; npm `private: true` and `UNLICENSED` intentionally prevent accidental publication. Go toolchain notices are included. No new language feature. The prior public 0.0.9 MIT scope does not automatically license newer private versions. See source `PUBLICATION.md` for release gates.
