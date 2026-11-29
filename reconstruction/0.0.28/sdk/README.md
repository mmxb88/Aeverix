# Reconstructed client SDKs (0.0.25, private candidate)

Build the native CLI locally: `go build -o aevrix ./cmd/aevrix` (Windows: `aevrix.exe`). The npm MCP package contains the MCP server, not this CLI. Use a trusted absolute executable path and ensure its provenance. The SDKs are subprocess wrappers, not FFI, original historical SDKs, a persistent runtime, or remote services. No dependencies beyond the native CLI and host standard library. Each run starts a process. Calls support four engine choices, explicit logical budget (1..10000), max 65536 UTF-8 source bytes and raw byte output. Isolated engines require supported Linux amd64 and prlimit. No SDK batch API yet; use the existing MCP `aevrix_batch` or Go scheduler. Do not use arbitrary executables; timeout controls direct child only, not an OS sandbox or process-tree guarantee. Python captures trusted CLI output in memory before checking size; Rust and Node use bounded output readers. Rust source has not been compiled (toolchain unavailable in validation environment).

Python, with `PYTHONPATH=sdk/python`:
```python
from aeverix import Client
c = Client('/absolute/path/to/aevrix')
print(c.run('emit 6*7;', allow_emit=True).decode())
```
Node.js, from source root:
```js
const {Client} = require('./sdk/javascript/index.cjs');
const c = new Client('/absolute/path/to/aevrix');
console.log(c.run('emit 6*7;', {allowEmit:true}).toString('utf8'));
```
Rust (draft), path dependency `aeverix-sdk = { path = "sdk/rust" }`:
```rust
use aeverix_sdk::{Client, Engine};
let c = Client::new("/absolute/path/to/aevrix", std::time::Duration::from_secs(5))?;
let bytes = c.run_with_permissions("emit 6*7;", Engine::Bytecode, 100, true)?;
```
Local Linux verification: `python tests/sdk_smoke.py /absolute/path/to/aevrix`, `node tests/sdk_smoke.cjs /absolute/path/to/aevrix`. Rust pending: `AEVRIX_CLI=/absolute/path/to/aevrix cargo test --offline --manifest-path sdk/rust/Cargo.toml`.

Output is denied by default. Only the trusted host should set the explicit permission.

0.0.19: Python `run(..., output_bytes=1024, list_elements=128)` and Node `run(..., {outputBytes:1024,listElements:128})` accept integer reductions from the default 65536 output bytes/4096 list elements. Zero is valid. These SDKs still return raw bytes. Rust retains default budgets only and has not been compiled. MCP supports per-job `output_bytes` and `list_elements` independently; native CLI and WASI support up to 262144 bytes when explicitly selected.

0.0.20: SDK subprocess timeouts remain unchanged; the CLI separately supports `-timeout-ms` for cooperative execution. SDKs do not expose the new flag yet.

## 0.0.25 — typed values and cooperative deadlines

Python: `c.run_values('emit 6*7;', allow_emit=True, timeout_ms=1000)` returns `[42]`; `run_structured` returns a dict with `steps` and `values`. Node: `c.runValues('emit 6*7;', {allowEmit:true, timeoutMs:1000})` returns `[42n]`; `runStructured` returns `{steps, values}`. All language ints and list elements are native Python `int` or JS `BigInt`; booleans remain boolean; valid UTF-8 strings are text, invalid UTF-8 strings are bytes/Buffer. JS BigInt must be deliberately converted back to decimal strings for JSON serialization. Output order preserved; arrays/lists fresh on each call. Direct engines only for typed mode; legacy bytes mode still offers four engines. The optional execution deadline is separate from the constructor's subprocess timeout, not an OS sandbox. Both SDKs validate the result envelope and payloads, refuse malformed results and unsuccessful execution, and retain existing 64 KiB language output and 4096 list budget bounds. JSON response size cap is 4 MiB (Python checks after capture; Node bounds capture). Node uses native JSON.parse, which does not reject duplicate fields; trust and verify the CLI executable. No remote MCP client or batch API.

Rust draft: `c.run_structured_json(code, Engine::Bytecode, 100, true, 1000)` requests structured JSON and returns a UTF-8 `String`, with a 4 MiB bounded reader. It does not decode or validate the JSON schema and is not compiled or tested here. Existing Rust text API is retained.

New integration tests: `python tests/sdk_structured_smoke.py /absolute/path/to/aevrix` and `node tests/sdk_structured_smoke.cjs /absolute/path/to/aevrix`. Rust pending: `AEVRIX_CLI=/absolute/path/to/aevrix cargo test --offline --manifest-path sdk/rust/Cargo.toml`.

0.0.28: Python and Node support `engine="auto"` / `engine: "auto"` for raw and typed results. The choice is made by the CLI; defaults remain bytecode. Rust unchanged.
