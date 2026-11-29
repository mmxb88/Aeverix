# AEVRIX reconstruction 0.0.22 (private candidate)

The release notes below preserve historical validation snapshots; see the final 0.0.20 section for the current status.

New reference implementation; not the recovered original engine. Adds top-level named functions with typed parameters and returns (`int` is signed 64-bit; also `bool`, `string`), forward calls, direct and mutual recursion, and early return through conditional branches. Types are checked at runtime on executed calls, not statically. Function scopes contain parameters and local bindings only; no access to caller variables or globals. Functions may emit output; failed execution returns no partial output. Maximum 16 parameters and 32 active calls (including argument evaluation), shared instruction budget of 10,000 steps, 64 KiB input/output, nesting limit of 64. No host calls. These logical bounds are not a hard CPU, RAM or wall-clock sandbox.

```sh
go test -count=1 -race ./...
go vet ./...
go run ./cmd/aevrix examples/functions.aev
go run ./cmd/aevrix -check examples/decision.aev
go run ./cmd/aevrix-mcp
```

The factorial example produces `720`. `-check` performs bounded execution without printing; it is not a static checker. MCP stdio retains initialize, initialized notification, ping, tools/list and tools/call (`aevrix_run`); external client interoperability is not certified. No recovered original bytecode VM, WASM, C99, OpenCL, resource scheduler, installers or complete Stripe server. No original performance claims. No dependencies or GitHub workflows. See TESTS.txt for local validation, including both old and new tests. Original Professional archive is maintained separately.

## 0.0.3 — internal bytecode VM

New reconstruction, not the original engine. Compile once with `core.Compile(source)`, then execute the immutable program repeatedly with `Program.Execute(budget)`. Each run has private state and an independent logical budget. Internal opcodes, bounded compiler (131,072 instructions), stack guard (1,024 values per frame), checked arithmetic, short-circuit branching, function calls and local scopes. No externally loadable bytecode or host calls. Reference interpreter remains default. Select `-engine bytecode` in CLI or `engine: "bytecode"` in MCP tool arguments. Runtime error, output and logical step parity tested on 48 historical cases plus 800 generated/budget comparisons and 8 additional edge programs; 640 concurrent successful executions and 640 deliberate budget failures tested with `-race`. Three MCP test suites, local stdio process test, CLI build and go vet pass. This is not an OS-level resource sandbox.

Benchmark (factorial of 12, three 150 ms runs, Linux amd64 Go 1.23.2, medians): reference parse+execute 10,498 ns/op, bytecode compile+execute 14,647 ns/op, precompiled reuse 6,947 ns/op. Reuse includes execution only; it does not isolate interpreter evaluation or establish a general VM speed advantage. No production workload or original engine comparisons. See BENCHMARK.txt. WASM/C99/OpenCL and original installer remain unavailable. No workflow files.

## 0.0.4 — checked native arithmetic and bounded MCP cache

The bytecode engine now uses checked native signed 64-bit integer arithmetic; the reference engine retains big.Int as an independent oracle. 121,644 boundary, seeded random and mixed-type comparisons passed. Existing differential/budget tests remain in place. The optional bytecode path in each MCP session uses a thread-safe exact-source LRU cache, at most 16 entries, 128 KiB source bytes and 32,768 retained bytecode instructions. Oversized compiled programs bypass retention; invalid source or budget is not cached. Fresh VM state and step budget on every execution, including cache hits. Cache misses serialize compilation per cache, and callers retaining returned Program pointers may keep evicted data alive. These are logical retention limits, not process heap, RSS, CPU or wall-clock isolation. Reference remains default. Race detector, go vet, four MCP test functions, CLI and actual stdio exchange passed. No workflows or external dependencies.

Fresh before/after benchmark, same Linux amd64 Go 1.23.2 environment, factorial of 12, three 100 ms runs, medians: precompiled reuse 6550 -> 5560 ns/op, 9098 -> 8298 B/op, 115 -> 70 allocations/op. Final cached execution 5699 ns/op versus 13925 ns/op for compile+execute; compilation excluded on hits. Short microbenchmark only, no production or original engine comparison. Full measurements in BENCHMARK.txt. Native installers and WASM/C99/OpenCL still absent. Original engine and full Stripe integration remain unrecovered.

## 0.0.5 — Linux process resource limits (opt-in)

`-engine isolated-reference` and `-engine isolated-bytecode` in CLI or the corresponding MCP `engine` argument execute a fresh child per call. Linux amd64 with trusted `/usr/bin/prlimit` from util-linux required; unsupported systems fail closed, no silent fallback. The kernel limits are applied **before** the child executable starts and checked again inside the worker. Hard and soft CPU limit 1 second, virtual address-space limit 2 GiB (not resident RAM), 64 file descriptors, core dumps disabled. Parent wall deadline 2 seconds with up to 100 ms pipe cleanup, one concurrent isolated call per parent, bounded stdin/stdout, sanitized child environment, GOMAXPROCS=1 and advisory GOMEMLIMIT=64MiB. Byte transport preserves non-UTF8 string output in the CLI. No persistent bytecode cache in isolated mode. The original in-process modes remain available and default is unchanged; they do not inherit these limits.

Not a security sandbox: no namespaces, seccomp, hard RSS/cgroup limit, OS user separation or network/filesystem restrictions. The language itself exposes no host calls. Parent MCP parsing is outside child limits. No general untrusted native-code execution permitted. A trusted administrator must provision the executable and prlimit. Limits on Windows/macOS not implemented. This is a separate new implementation, not recovered original code.

Local evidence in TESTS-0.0.5.txt: all Go suites passed with race detector, go vet passed, 25 integration assertions using non-race built executables including CLI/MCP equivalence, invalid inputs, direct worker refusal, kernel readback, independent memory mapping and CPU probes. Go unit tests additionally exercise supervisor deadline (sleep), output cap and cancellation. Reproduce with:

```sh
go test -race -count=1 ./...
go vet ./...
go build -o /tmp/aevrix ./cmd/aevrix
go build -o /tmp/aevrix-mcp ./cmd/aevrix-mcp
python3 tests/isolated_smoke.py /tmp/aevrix /tmp/aevrix-mcp
/tmp/aevrix -engine isolated-bytecode examples/functions.aev
```

Previous BENCHMARK.txt describes 0.0.4, not 0.0.5. No new performance claim; process startup introduces overhead. Native backends, original engine and commercial Stripe service remain incomplete. No GitHub workflows.

## 0.0.6 — portable WebAssembly runtime (WASI Preview 1)

The reconstructed reference interpreter and internal bytecode VM now compile into a standalone WASI command. This is a Go runtime port, not direct AEVRIX-to-WASM code generation, and it is not a browser module. Input is AEVRIX source on stdin; successful output is byte-exact stdout and failures return nonzero with stderr and no language output. Budget, source/output caps, recursion and host-call restrictions remain those of the existing engines. WASI mode does not inherit Linux isolated-worker CPU or virtual-address-space limits.

```sh
GOOS=wasip1 GOARCH=wasm CGO_ENABLED=0 go build -trimpath -o aevrix-wasi.wasm ./cmd/aevrix-wasi
node --no-warnings tests/run_wasi.mjs aevrix-wasi.wasm -engine bytecode < examples/functions.aev
# version requires EOF on stdin (e.g. </dev/null)
go build -trimpath -o /tmp/aevrix-wasi-native ./cmd/aevrix-wasi
python3 tests/wasi_smoke.py /tmp/aevrix-wasi-native aevrix-wasi.wasm
```

Local Go 1.23.2 / Node 22.16.0 on Linux amd64: 38 native/WASI parity cases (19 per engine), Go race suite, go vet, 25 Linux isolation integration assertions passed. Two successive same-environment WASM builds match byte-for-byte (3,595,951 bytes, SHA-256 1a76991d20beb70c8b9f2e2c5153fa9c7b52f49e54029b3a10931322d5c169b8). The Node runner uses no preopened guest directories and no guest environment variables; stdin is staged in a private temporary regular file, which avoids observed intermittent EAGAIN reading large piped inputs in Node WASI. Output/error staging files are size checked before replay; this is not a general guest disk quota. The runner is for the trusted bundled module, not arbitrary hostile WASM, and requires EOF or the input cap. Node WASI is not a security sandbox. The test harness uses a ten-second timeout per process; production needs an external supervisor, actual runtime memory/fuel limits, and security review. No browser, independent WASI runtime, cross-OS execution, new performance benchmark or original source equivalence is claimed. See TESTS-0.0.6.txt. C99/OpenCL and full Stripe service remain incomplete; no GitHub Actions or deployment.

## Reconstruction 0.0.7 — portable C99 target

`GenerateC99` and `cmd/aevrix-c99` generate a standalone C99 translation unit containing immutable compiled bytecode and a portable execution runtime. This is not direct native-code lowering of individual operations: the C99 executable interprets the embedded bytecode without Go or a runtime source parser. The compiler accepts the current reconstructed language, not the unavailable original AEVRIX grammar. No arbitrary external bytecode loader or host-call interface is exposed. The generated C source should be treated as trusted compiler output, not as a sandbox for arbitrary C code.

```sh
go build -o aevrix-c99 ./cmd/aevrix-c99
./aevrix-c99 examples/functions.aev > factorial.c
cc -std=c99 -pedantic-errors -Wall -Wextra -Werror -O2 factorial.c -o factorial
./factorial 1000  # 720
```

A generated program accepts an optional logical instruction budget (1–10000). Signed arithmetic is checked before the C operation; `INT64_MIN % -1` is handled without undefined behavior. String data is escaped as byte values, including embedded NULs and UTF-8. Long strings use byte arrays. Output is buffered and discarded on evaluation failure. Stack, recursion, binding count and output are bounded. The C executable does not inherit the Go isolated-worker resource limits, and no C99 hard CPU/RAM or OS sandbox is claimed. Linux x86-64 only tested. Windows/macOS and OpenCL remain unvalidated.

Validation: `go test -race -count=1 ./...`, `go vet ./...`, `python tests/c99_smoke.py <native-cli> <c99-generator> gcc clang` (60 source cases, 114 strict UBSan builds, 459 exact comparisons of exit status/stdout/stderr, including 3 generation-time refusals), native/WASI parity (38), Linux isolation integration (25). C99 generation deterministic for the tested compilable inputs. No speedup claim or cross-platform runtime claim. See TESTS-0.0.7.txt. No workflows or deployment.

## Reconstruction 0.0.8 — offline portable distributions

Three portable ZIP distributions (Linux amd64, Windows amd64, macOS arm64), each containing CLI, MCP stdio server, C99 generator, examples, local setup guide, MCP configuration template and SHA-256 manifest. Build locally without GitHub Actions or external Go dependencies:

```sh
python3 scripts/package_release.py --out dist
python3 scripts/opencl_probe.py
```

The OpenCL loader exists on the validation host, but `clGetPlatformIDs` returns -1001 with zero platforms. The new probe is diagnostic only, not an OpenCL execution backend. GPU acceleration is deferred until an actual device/runtime can be tested; no speedup claim. CPU engines remain unchanged. Linux archive tested after extraction: CLI reference and bytecode output 720; strict GCC-generated executable output 720; 25 Linux isolation/MCP assertions passed. Go race tests and go vet passed. All three ZIP CRCs and internal SHA-256 manifests verified, nine executable formats checked; a second Linux archive build was byte-identical. Windows/macOS cross-builds are unsigned, not notarized or runtime-tested. No new full C99/WASI parity run in this release. These are extract-and-run portable distributions, not MSI/PKG installers. Original source, complete commercial service and public registry publication remain unavailable/uncompleted. See TESTS-0.0.8.txt.

## Reconstruction 0.0.9 — MCP publication candidate

A self-contained npm tarball bundles three native stdio server builds and a checksum-verifying Node launcher. The proposed registry identity is `io.github.mmxb88/aeverix` and npm package is `aeverix-mcp`. Neither has been reserved or published. `server.json` is a candidate for the official registry; remote schema/package/ownership validation is pending. No license to redistribute publicly is granted by the draft metadata (`UNLICENSED`); confirm the intended core license before public publication. The original repository remains inaccessible.

Local npm installation and 46 independent JSON-RPC integration assertions passed on Linux, including negotiation for two legacy protocol versions, four engines, schema errors, notification silence and tampered binary rejection. Added strict argument type/range/unknown-field checks. Go race suite and vet passed. SDK installation failed due to DNS, so this is not official SDK certification. Windows/macOS are cross-builds only; modern stateless protocol and full security sandbox not implemented. No GitHub Actions, deployments, live payments or public publication.

Build locally with `python scripts/package_mcp.py --out dist`; test with `python tests/mcp_package_smoke.py dist/aeverix-mcp-0.0.9.tgz`. Use the official Registry quickstart and authenticate as the namespace owner after the npm package is approved and published. No credentials belong in source or logs.

## 0.0.10 — unpublished FIFO/batch reconstruction

This candidate does not replace published 0.0.9. `core.NewScheduler(workers)` provides a shared Go scheduler for concurrent callers; `Scheduler.RunBatch(ctx,jobs)` atomically admits 1–16 bytecode jobs, assigns FIFO admission and dequeue sequence numbers, and returns input-ordered independent outcomes. 1–4 workers, at most 32 queued+active jobs, 256 KiB source per batch, 512 KiB queued+active source per scheduler. Each job uses its own 1–10,000 logical-step budget and 64 KiB input/output cap; cached programs are immutable with private execution state. Invalid or saturated batches are rejected as a whole. Cancellation skips queued jobs at dequeue; running jobs finish their budget. Close drains and rejects further admission. Source and slot caps do not cover caller-retained results, compiled state, Go heap or physical RAM. `WorkerProfile(cpu,memoryMiB)` selects a static worker count from CPU slots and a 32 MiB/worker planning assumption; no adaptive monitoring, hard RAM enforcement, or isolation for batch execution. FIFO means dequeue order, not completion or CPU start order; no cross-process fairness. MCP stdio reads one request at a time, not a multi-client service.

MCP adds `aevrix_batch`, preserving `aevrix_run`. Example arguments: `{"jobs":[{"code":"emit 6*7;","budget":100},{"code":"emit 1/0;"}]}`. The text content contains a JSON array of index, output_base64 (standard padded base64, all outputs), steps, optional error and sequence. Per-job failure is not a whole-batch failure. Existing transport message cap still applies. Package candidate is private evaluation only; previous public MIT 0.0.9 remains unchanged. No publication, workflow or deployment.

Evidence: 384 concurrent FIFO outcomes across 1/2/4 workers, 512 differential budget comparisons against individual bytecode execution, deterministic saturation and 16 canceled queued jobs, profile checks, 20 repeated scheduler test runs with race detector, full Go race suite, vet, 25 Linux isolation assertions, and 52 npm/MCP offline assertions. Short warm-cache microbenchmark, 16 factorial jobs per batch, median of three 100ms runs: 1 worker 154667 ns/batch, 2 workers 133603, 4 workers 137379. Not a comparison with the historic engine or proof of production throughput. Original scheduler/SDKs and dynamic WASM remain unrecovered. See TESTS-0.0.10.txt.

## Reconstruction 0.0.11 — adaptive dispatch ceiling (private candidate)

`NewAdaptiveScheduler()` samples visible Linux cgroup v2 `cpu.max`, `memory.current`, `memory.max` and `memory.high` every 250 ms, using the smallest visible ancestor headroom and CPU quota, capped by GOMAXPROCS and four workers. The heuristic reserves 32 MiB plus 32 MiB per worker, with a one-worker floor. Unknown, malformed or unsupported measurements fall back to one worker. A conventional cgroup2 mount rooted at `/` is required; hidden ancestors and nonstandard mounts are not inferred. The active ceiling can shrink without canceling running jobs, and FIFO dispatch remains intact. `SetWorkerLimit` allows explicit adjustment within the scheduler's configured maximum; `WorkerLimit` reports the current ceiling. MCP `aevrix_batch` uses the adaptive scheduler; the public 0.0.9 release remains unchanged.

This is dynamic dispatch sizing, not CPU utilization feedback, a hard memory limit, memory reservation, CPU throttling, or production multitenant isolation. Memory pressure alone does not reject jobs. Cgroup memory includes other workloads. Running jobs finish their logical budgets. On platforms without observable cgroup v2, adaptive MCP batch uses one worker. Sampling is periodic and may miss short spikes. Existing optional isolated single-run mode is unchanged. No GPU or historical benchmark claims. See TESTS-0.0.11.txt.

## Reconstruction 0.0.12 — SDK clients (private candidate)

New `-stdin` native CLI interface and dependency-free Python and Node.js subprocess SDKs. Rust standard-library SDK source and integration test supplied, **not compiled** (no Rust toolchain). See `sdk/README.md`. Python 4 test methods covering 46 scenarios/check groups and Node 45 assertions passed on Linux, including binary output, errors and deadline refusal. Go race/vet, 25 Linux isolation and 52 npm/MCP checks passed. SDKs execute one program per subprocess; no persistent cache/batch SDK interface, FFI or recovered original SDK contract. Existing Go/MCP batch unchanged. Windows/macOS MCP cross-builds only. Private candidate; public MIT 0.0.9 unchanged.

## Reconstruction 0.0.13 — original alpha assertion syntax

The user recovered the founding project description and original example. `assert expression;` now accepts a boolean expression in the reference interpreter, bytecode VM and generated C99, with the WASI port inheriting the same semantics. False assertions fail with `assertion failed`; non-booleans fail with `assert needs boolean`. The statement and expression consume normal logical budget; error returns no partial output. `assert` is a reserved word. These details are reconstructed choices, not a recovered historical formal specification. `examples/original-alpha.aev` reproduces the supplied example exactly and returns `64\napproved\n`. The example runs on all four native modes, and is covered in WASI, C99 and MCP tests. See FOUNDING-REQUIREMENTS.md for remaining gaps. Static typing, explicit capabilities/permissions and structured diagnostics/traces are not complete. Public 0.0.9 unchanged; no workflow or deployment.

Local tests: 12 assertion cases, each compared at 40 budgets (480 differential comparisons, plus 12 full-budget comparisons); four invalid syntax/identifier cases rejected by both paths; full Go race suite and vet, 508 C99 comparisons and 126 strict UBSan builds, 46 WASI checks, 25 Linux integration checks, 61 offline npm/MCP assertions, four Python SDK test methods and 45 Node SDK assertions passed. Rust not compiled. See TESTS-0.0.13.txt.

## Reconstruction 0.0.14 — historical static analysis and expression functions

`core.Check(source)` statically checks all branches and function bodies without execution, validates int/bool/string types and guaranteed returns, and reports actual internal opcode count, parameter/let declaration count, function count and conservative required permissions. `aevrix -check` now prints JSON rather than running silently; `-strict` opts into static checking before CLI execution. MCP adds `aevrix_check` with a code-only schema. The historical expression-bodied syntax `fn calculate(a:int,b:int):int = a*b+10;` lowers to one return and coexists with block functions. Both run paths retain their previous runtime behavior unless CLI strict checking is requested. Analysis is not an execution guarantee: value-dependent arithmetic, failed asserts and recursion limits remain runtime errors. Permission reporting is not permission enforcement. No exact source-span diagnostics, repeat, choose, builtins or lists yet. Existing 16 parameter/32 active call limits remain. New output schema is reconstructed, not proven identical to original. MCP check does not change existing run/batch semantics; duplicate JSON keys/UTF-8/depth hardening remains pending.

Local Go 1.23.2 Linux amd64 validation: 12 accepted static cases, 36 rejected, 300 budget comparisons of historical and block functions across interpreter/VM, 23 independent CLI assertions, 48 WASI parity cases, 516 C99 comparisons and 128 strict sanitized builds, 25 Linux integration checks, 70 offline npm/MCP assertions, four Python methods and 45 Node assertions. Full Go race suite and go vet passed. Rust not compiled; Windows/macOS MCP cross-build only; official SDK not retested. Public 0.0.9 unchanged. See TESTS-0.0.14.txt.

## 0.0.15 — explicit output permission (private)

`core.Authorize(src, core.Permissions{})` rejects every syntactic emit, even unused functions and dead branches, before execution. CLI/WASI use `-allow-emit`, C99 generator uses `-allow-emit` at generation time (generated executable embeds the approved source and does not implement revocation), MCP/npm use host-only `--allow-emit` at process startup. MCP denied batches are rejected before admission, including malformed source under default deny. No request field can grant permission. CLI check and MCP check do not need a grant. Python `allow_emit=True`, Node `allowEmit:true`, Rust draft `run_with_permissions` explicitly opt in. Existing trusted low-level Go APIs remain permissive and MUST NOT be exposed to untrusted source without host authorization. Isolated worker repeats the check, but the wire protocol is host-local, not authentication. No filesystem/network/system calls in the language; no new OS sandbox. Output grant does not imply static type validation unless requested. This intentionally changes candidate CLI/SDK/MCP output defaults, not published 0.0.9. See TESTS-0.0.15.txt.

## 0.0.16 — historical deterministic builtins and selective choose

Restores `min(int,int)`, `max(int,int)`, `abs(int)`, `clamp(int,int,int)` and `len(string)` (byte length), returning signed int64. `choose(bool,a,b)` evaluates only its selected expression, with no fuel charged to the unused branch. In static checking both branches must be well typed and have the same type. Ordinary execution remains permissive for unused expressions. Builtin names are reserved; arguments are evaluated left to right, checked before evaluating the next argument. `abs(MinInt64)` and inverted clamp bounds fail atomically. Reference interpreter, VM, static checker, generated C99 executor and WASI support the same features. No host access. The historical exact opcode/fuel convention is unavailable; the reconstructed logical tick parity is maintained. Existing 16 parameter / 32 call ceilings are unchanged. All execution entry points retain the 0.0.15 host permission policy; low-level Go callers must authorize separately.

Run the historical sample: `go run ./cmd/aevrix -allow-emit -strict examples/historical-builtins.aev` (100 then 120). Local test records in TESTS-0.0.16.txt. No new performance claim; Rust draft not compiled, Windows/macOS MCP cross-build only. Next: bounded nested repeat, immutable integer lists, cancellation, resource budgets and traces. Public MIT 0.0.9 unchanged; candidate private.

## 0.0.17 — bounded historical `repeat`

`repeat count { ... }` evaluates an integer count once, accepts 0..10,000, and supports nested loops with a fresh lexical scope for each iteration. A statement tick, count-expression ticks and one tick per entered iteration (even empty bodies) use the global fuel; body ticks are additional. This is a reconstructed fuel convention, not recovered original opcode accounting. Zero skips the body, but static analysis and host permission traversal inspect it. Negative or oversized counts fail before body execution; return exits the enclosing function. Static analysis does not treat any repeat as proving a guaranteed return. Bytecode contains a compact back-edge and per-frame bounded counter stack, not unrolled code; C99 mirrors it. All errors discard partial language output. The hard per-loop maximum is not a promise that 10,000 iterations fit into 10,000 global steps. Native, WASI, C99 and MCP tests passed locally; see TESTS-0.0.17.txt. No new performance claim. Lists and configurable budgets remain pending; public 0.0.9 unchanged.

```sh
go run ./cmd/aevrix -strict -allow-emit examples/repeat.aev
```

## 0.0.18 — immutable typed integer lists (private candidate)

Historical `ints`, `ints(...)`, `at(xs,index)` and `count(xs)` restored across reference, bytecode, WASI and generated C99 executor. `ints` is a signed int64 list type usable in parameters, returns and `choose`. Construct 0–256 elements per list; 4096 cumulative newly constructed elements per execution (32768 bytes of element payload). Copies on construction, immutable aliases, no mutation API; zero-based checked index. Each execution has independent quota; function calls and loops share it. `emit` retains the reconstructed newline-delimited text interface with bracket/comma list formatting, not the original structured aggregate result. Example `examples/lists.aev` yields `10`, `3`, `[10, 20, 30]` on separate lines. `ints`, `at` and `count` are now reserved; user-defined functions of those names need renaming. Empty lists are allowed; list equality and other operators are rejected (historical contract unknown). Parser expression token limit raised from 512 to 1024 to accept 256 simple arguments; other source/stack/fuel limits still apply. C99 uses a private fixed 32 KiB arena; Go allocates list payload on construction. Quota is not a process heap cap. No new performance claim. Strict validation remains opt-in for execution, host grant for emit mandatory at interfaces. Rust remains uncompiled; SDK output remains bytes. See TESTS-0.0.18.txt for actual local validations. Public 0.0.9 unchanged.

## 0.0.19 — configurable resource budgets (private candidate)

Historical CLI `aevrix -fuel=5000 -output-bytes=262144 -list-elements=2048 -allow-emit example.aev` restored; `-budget` remains an alias, conflicting explicit aliases rejected. Defaults: 10000 fuel, 65536 output bytes, 4096 newly constructed list elements. `core.Limits` permits fuel 1..10000, output 0..262144 bytes and list elements 0..4096. Zero output/list limits permit pure programs/empty lists. Source cap remains 65536 bytes; per-list cap 256. `RunWithLimits`, `RunBytecodeWithLimits`, `Program.ExecuteWithLimits`, `Cache.RunWithLimits` and isolated child use per-run budgets. Existing APIs retain defaults. CLI `-check` reports configured limits without execution. WASI accepts the same flags; trusted runner replay cap raised for output only. C99 generator fixes limits at generation; executable positional fuel may only reduce that ceiling. MCP `aevrix_run` and each `aevrix_batch` job accept optional `output_bytes` and `list_elements` alongside existing `budget`, with output limited to 65536 bytes. `Scheduler.RunBatchWithLimits` preserves old batch API, atomic admission, per-job quotas and ordered independent results. Python `output_bytes`/`list_elements` and Node `outputBytes`/`listElements` support the lower transport cap. No Rust budget-extension or compilation yet. Permission policy unchanged, static validation remains opt-in. Output counts language bytes including newline, not JSON wire bytes; list budget counts payload elements, not heap/RSS. 256 KiB is a reconstructed CLI ceiling based on historical example, not verified original maximum. Internal worker protocol changed to explicit Limits; not a public API. No additional OS sandbox or hard memory guarantee. No performance claim. See TESTS-0.0.19.txt. Public 0.0.9 unchanged.


## 0.0.20 — cooperative cancellation and deadlines (private candidate)

The historical cancellable runtime is reconstructed using Go contexts. `core.RunContext(ctx, source, limits)`, `core.RunBytecodeContext`, `Program.ExecuteContext`, `Cache.RunContext` and the existing `Scheduler.RunBatchWithLimits` support cancellation. Context checks at logical instruction boundaries (including empty loop iterations), before execution and before returning success do not consume fuel. Expired deadlines are checked against the clock, even if the timer goroutine has not run. A cancelled execution returns zero Result and a context error; completed batch jobs remain valid, canceled jobs return individual errors. Queued jobs are drained/skipped in FIFO order; active jobs stop cooperatively. Reuse after cancellation is supported. The old Go APIs continue to run without a deadline. Source parsing, compilation, cache lock acquisition and individual operations are bounded but not preempted; no strict wall-clock or whole-process guarantee.

CLI and WASI support `-timeout-ms=500` (0 disables the extra deadline, maximum 60000). The native CLI handles interrupt during execution, after source reading; isolated mode uses the parent context to terminate the worker, retaining its existing independent kernel/wall limits. Timeout starts after source input and before preflight checks. `aevrix_run` and `aevrix_batch` support optional integer `timeout_ms` 1..1000, default 1000. A batch shares one deadline including scheduler wait, not one deadline per job. Permission enforcement and budgets unchanged. MCP remains sequential stdio; no concurrent reception of cancellation notifications or hard deadline on transport/preflight. C99-generated executables retain fuel but no cooperative wall-clock API; use an external process deadline. Python/Node/Rust wrappers retain their existing process timeout, not a new in-process cancellation API.

Validation Linux amd64 Go 1.23.2 / Node 22.16.0: deterministic cancellation across reference, compiled, uncached/cached bytecode, active and queued batch, recovery, nil and expired contexts; 20 race repetitions; 51 independent timeout/schema/atomicity integration checks (1ms isolated and WASI actually expired, native direct completed; batch returned 16 deadline errors with no output). 123 budget checks, 96 WASI, 821 C99 comparisons and 204 GCC/Clang UBSan builds, 105 npm/MCP, 43 permissions, 25 isolation, 23 CLI, 71 Node assertions, 5 Python methods; full Go race and vet passed. Initial integration assertion expected null rather than existing empty base64 string on batch failure; harness fixed and rerun. No Rust compilation or real Windows/macOS execution. No new performance measurement; polling overhead unmeasured. Public 0.0.9 remains unchanged. Next: deterministic source-positioned JSON traces, verified diagnostics, structured SDK outputs; strict MCP JSON hardening remains pending.

## 0.0.21 — logical JSON execution traces (private)

Direct reference and bytecode engines expose `RunTraceContext`; native CLI and WASI accept `-trace` with existing `-allow-emit` and limits. One-based original source line and scanner column, one event per consumed fuel unit, no timestamps or variable values in events. Expressions use their first token. Successful output is a UTF-8 string in `output` or lossless Base64 in `output_base64` when bytes are not valid UTF-8; errors omit both and carry a coarse code. Last event is not guaranteed to be the precise fault location. Cancellation timing is not deterministic. Isolated workers, C99, MCP and SDK trace interfaces are not implemented. Linux amd64 Go race/vet and native/WASI, C99, MCP, permission, budget, cancellation, isolation and SDK regression suites passed; see TESTS-0.0.21.txt. The trusted WASI runner permits up to 4 MiB of trace JSON, retaining its prior ordinary-output cap. No publication, deployment or new performance claims.

Run: `go test -count=1 -race ./...`, `go vet ./...`, `go run ./cmd/aevrix -trace -allow-emit examples/decision.aev`.

## 0.0.22 — static diagnostics and verified single-token correction

`core.Diagnose(source)` and native `aevrix -diagnose [-stdin | file.aev]` return `aevrix.diagnostic.v1`. Valid source returns analysis; rejected source returns one diagnostic, with a stable coarse code, bounded message, one-based line/character column, and optional verified edit. Expressions use their first token or the innermost failing expression; parser errors use a mapped token where possible, otherwise the current scanner boundary. Zero means unavailable. UTF-8 byte offsets for edits are zero-based, end-exclusive. Initial BOM is ignored in column counts.

The ordinary static checker is authoritative. A single missing semicolon at EOF, before a closing brace, or before a statement keyword may yield one insertion after the previous token, including before trailing comments. The entire edited source must pass `Check` before an edit is exposed. No source changes, execution, permission grants or runtime-success guarantee; the corrected analysis lists required permissions. Programs with multiple errors may get no fix. Messages may contain source identifiers or literals, so handle reports as private source-derived data. This is a native CLI/core feature; MCP, WASI and SDK interfaces remain unchanged. Exact runtime fault positions and arbitrary repair are not implemented. See TESTS-0.0.22.txt for local evidence. Public 0.0.9 remains unchanged.
