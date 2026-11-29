# Historical specification recovery — founding kernel through PR #39

Source: user-pasted historical conversation (founding project and detailed evolution through PR #39, ending at 7fb53784c8450e34e23aec0a837d67b60b9073fd). This is a transcript-derived specification, NOT recovered original code or independently verified historical CI. Duplicate passages (PR #13, PR #25/#27) counted once. Original repository mmxb8/Aevrix is inaccessible in prior recovery; historical refs are provenance clues, not authorization to bypass suspension. Current comparison baseline: reconstructed 0.0.13, commit 46390f5e8dd7e095c5baab229dd9dd51739d0e5f. Current parser, functions, CLI, VM, MCP and scheduler files inspected at baseline; other statuses from checked-in validation records and tree inventory. No new implementation or test execution in this audit.

## Language contract and security

Original examples must be accepted without rewriting source, with original structured result contract where specified:
```aev
let budget = 100;
let cost = 12 * 3;
assert cost < budget;
emit budget - cost;
emit "approved";
```
Historical output: 64 and approved.
```aev
let tasks = 3;
repeat tasks {
    emit "Task completed";
}
```
Repeat is bounded to 10,000 repetitions per loop plus shared instruction budget; nested loops supported.
```aev
fn budget(requested: int, limit: int): int =
    clamp(requested, 0, limit);
fn approved(amount: int): bool = amount > 0;
let cpu = budget(150, 100);
if approved(cpu) { emit cpu; }
```
```aev
fn factorial(n: int): int =
    choose(n < 2, 1, factorial(n-1)*n);
emit factorial(5);
```
Expected 120. Selective choose must not evaluate unused branch. Original 64 parameters and 64 active calls; isolated parameters, no global access or permission bypass. Original static type checks; only actually executed instructions consume fuel. Immutable integer lists type ints:
```aev
fn first(xs: ints): int = at(xs, 0);
let tasks = ints(10, 20, 30);
emit first(tasks);
emit count(tasks);
emit tasks;
```
Expected structured result [10, 3, [10, 20, 30]]. 256 entries/list, 4096 cumulative entries per execution, 32 KiB list data; checked indices, immutable values, isolated output. The original CLI output format for every command is not fully specified by the excerpt; preserve structured SDK results and determine exact CLI wire schema from further evidence rather than assume. Builtins min, max, abs, clamp, len (byte length). Checked int64 arithmetic and errors. Host-controlled permission for emit, deny by default; no language filesystem, network or system commands. Trace records instruction, source line/column and execution order, no direct variable values; failure atomic (no partial language result). Cooperative runtime cancellation/deadline, not necessarily hard process isolation.

Historical CLI:
- aevrix -check examples/hello.aev: static inspection without execution; instructions, variables, required permissions, later function/list counts and limits.
- aevrix -trace -allow-emit examples/hello.aev: JSON traces including error location, stdin supported.
- aevrix -fuel=5000 -output-bytes=262144 -list-elements=2048 -allow-emit example.aev: configurable host budgets within safe ceilings. 256 KiB is a documented CLI example, not a verified global maximum; original MCP caps 64 KiB source/output, 10000 instructions and cooperative 1s deadline.
- aevrix -version: JSON name/version/founder/license/repository; historical example version 0.1.0-dev and old repo. Use current truthful repository/version in future distribution.
- aevrix, aevrix-mcp, aevrix-wasm, aevrix-c, aevrix-wasm-function (five tools). Exact flags for direct compilers not provided.

## Chronological provenance and status from transcript

| PR / historical checkpoint | Original reported functionality and status |
|---|---|
| 805f0c3d | native checked int64 arithmetic, zero allocation arithmetic path, check mode |
| 1e14bca8 | static conditions, lexical scopes, nested if/else |
| b953ae9d | nested repeat and deterministic traces; validation script fix |
| 3f6a1445 | min/max/abs/clamp/len; MIT, CONTRIBUTING, SECURITY, gitignore |
| 4b834258 | full kernel validation, JSON trace, stdin, deny-by-default permissions |
| 911becaf | typed expression-bodied functions, 64 parameters/calls; recursion deferred |
| #1 / a4261fc | bounded recursion and lazy choose, isolated frames, version metadata; merged; three OSs |
| #2 / 678bb97 | cancellation and deadlines; merged |
| #3 | immutable integer lists; merged |
| #4 | host resource budgets and enriched static analysis; merged |
| #5 / ca5dfba | per-execution frame arena, preallocated recursive buffers; merged |
| #6 | uint8 opcodes, arithmetic/mixed benchmark regression threshold 10%; subsequently reported validated |
| #7 / c9fc5ca | adaptive worker sizing and controlled program parallelism; merged |
| #8 | MCP stdio 2025-06-18, independent Python client, analysis and authorized/refused execution; merged |
| #9 | Go runtime WASI port, 9 scenarios, archive notices; merged |
| #10 | deterministic compiler-verified suggested fix (missing semicolon example); no execute or automatic file edits; merged |
| #11 | 6 native targets, 12 binaries, twice-built identical; merged |
| #12 | GitHub artifact attestation procedure; merged, effective attestation not confirmed |
| #13 | Python dependency-free host SDK; merged |
| #14 | Node ESM async SDK, exact int64 handling; merged |
| #15 | Rust SDK, exact int64, 2 MiB response ceiling; merged after combined tests |
| #16 | direct WASM integer immutable-variable subset, checked arithmetic, optional constant folding; merged |
| #17 | MCP rejects duplicate JSON keys, invalid UTF-8, excess JSON depth, malformed params and budgets; merged |
| #18 | read-only Linux PCI inventory NVIDIA/AMD/Intel, CPU default; merged |
| #19 | 3 tools x 6 targets, 18 binaries plus SDKs; merged |
| #20 | real archive-extracted native execution Linux amd64, Windows amd64, macOS arm64; merged |
| #21 | OCI STDIO container, non-root, no network, read-only filesystem in tests; official schema/hash; GHCR publication procedure; merged |
| #22 | official Python MCP SDK 1.12.4, dependency compatibility fixed; merged |
| #23 | deterministic direct C99 integer subset, optional folding, checked arithmetic and permissions; merged |
| #24 | MCP handshake negotiation 2025-06-18 and 2025-11-25; merged |
| #25 | direct WASM dynamic integer pure function parameters, checked +,-,*,/, safe JS host; merged |
| #26 | reproducible WASM benchmark and specialized two-parameter adapter; merged |
| #27 | 5 tools x 6 targets, 30 binaries; merged |
| #28 | OpenCL qualification with 256-element CPU/GPU comparison design, timeout/refusal/fallback; merged, no physical GPU verified |
| #29 | independent manifest verification, digest/owner/identity/transport/version, 6 cases; merged |
| #30 | independently downloaded verified archives retained seven days; merged, historical 71.3 MB bundle |
| #31 | official Python MCP SDK 1.12.4 and 1.26.0 for both 2025 revisions; merged |
| #32 | automatic distribution on main, install guide and qualification utility; merged; historic automation only, no new workflows authorized |
| #33 | dynamic WASM abs/min/max/clamp, bounds/errors; merged |
| #34 | dynamic WASM signed comparisons, nested lazy choose; merged |
| #35 | real OpenCL ABI test with POCL CPU, 256/256; compile/allocate/execute/read/free, reject CPU as GPU; merged |
| #36 | dynamic C99 pure functions, int64 checked arithmetic, nested conditions/math builtins, native caller interface, unchanged result on error; merged |
| #37 | VM/WASM/C99 common workload, independent oracle, 256 inputs, 11 cycles, median/min/max, same Linux; reported validated later |
| #38 | not described in supplied excerpt; do not invent |
| #39 / 7635429, 7fb5378 | adaptive recommendation planner: compile cost, expected executions, host-declared memory, engine availability/permissions, code/environment benchmark identity; corrected fail-closed memory check, required engine rejection, native permission, VM-specific checks. Open/validation pending at end, recommendation only, no automatic execution or hard RAM guarantee. |

## Historical performance and acceptance evidence (reported, not current measurements)

- Arithmetic 400484 oracle checks per run, three runs; multiplication median 48.31 -> 3.60 ns, 55 -> 0 B/op, reported 13.4x. Conditional fuzz 71691; repeat 49342; builtins 74729; full kernel 161242, CLI 9/9, simple compiled VM 180.3 ns/op, 64 B/op, 2 allocations (AMD EPYC Linux Go 1.23.2). Custom functions fuzz 70070, functional 8/8, errors 11/11. All reported zero failures.
- #1 recursion fuzz 653931, run 46109719274; #2 cancellation 641602, run 46109826913; #3 lists 672451, run 46109967877; #4 budgets 542485, run 46110056872. #3/#4 total 1214936. Do not add cumulative counts across overlapping stages.
- #5 first benchmark repeated calls 13040 -> 368 B, 102 -> 3 allocs, 18493 -> 16864 ns, recursion regressed; fixed benchmark (run 46110432539): repeated 13040 -> 192 B, 102 -> 1 alloc, 17.403 -> 16.695 us; recursive 5456 -> 64 B, 38 -> 1 alloc, 5.710 -> 4.957 us. #6 mixed time -9.5%, arithmetic -0.4%, run 46110620974.
- #9 9 WASI cases. #16 110 then 220 differential/reject cases, 105 modules 15545 -> 13960 bytes (-10.2%), run 46112696681; #20 660 WASM cases across three hosts. #23 C99 48 builds and 10 rejects.
- #25 484 then 12484 WASM dynamic cases, 8841 correct and 3643 expected errors, run 46114197233; #33 cumulative 22539 (4663 expected errors), run 46116429369; #34 cumulative 37386 (6324 expected errors), 14847 new, 847 compared directly to reference, run 46116704026.
- #26 first: 16.52 ns direct WASM, 20.84 JS checked BigInt, 27.46 safe adapter (218-byte module, AMD EPYC 9V45, Node24, nine sets x 262144 calls). Final same-host comparison AMD EPYC 9V74 Node 24.22.3: old 43.56, new 23.76, direct 19.96, checked JS 31.36 ns, reported adapter -45.4%, vs JS -24.2%, run 46114696475.
- #35 POCL real CPU OpenCL 256/256, run 46116813562. #36 C99 dynamic 20322 comparisons per platform, 40644 total Linux/macOS, 6404 errors and 2224 interpreter comparisons as reported (scope of latter counts not clarified), run 46116999272. #37 full process startup included, prior compilation excluded. No exact timing supplied here.
- Earlier 39.11x batch / 99.90% allocation / FIFO 512 / 723.91 runs/s claims in earlier audit not supplied in this excerpt; retain separately pending later history.
- None of these metrics imply general superiority, current reconstruction performance, audited security, or GPU speed.

## Current delta and ordered restoration gates

0.0.13 has checked arithmetic, uint8 opcodes, immutable reusable compiled program, cache, let/emit/assert/if, runtime typed block functions, recursion (16 params/32 active calls), Go scheduler and heuristic cgroup adaptation, optional Linux child limits, WASI runtime port, C99 generated bytecode executor, MCP run/batch, Python/Node wrappers (raw bytes) and uncompiled Rust draft. Original expression-body syntax, repeat, choose, five builtins, ints/at/count, type-checker, permission gate, structured result API, configurable output/list limits, genuine non-executing check, traces and compiler-verified diagnostics are absent. Core running jobs are not cooperatively canceled in current batch scheduler. Current MCP uses encoding/json without explicit duplicate-key/UTF8/depth guards; no analysis tool or host-controlled emit permission. Current SDK contracts differ: original Python aevrix_host.Aevrix.run(..., allow_emit=True) -> [42], Node ESM Aevrix async run(...,{allowEmit:true}), Rust 2 MiB response ceiling. Exact Rust API and full original JSON schema still missing. Current C99 embeds executor, not direct expression/function translation; WASI is not direct WASM. No direct WASM or constant folding, no historical frame arena, no engine recommendation planner. Linux OpenCL loader diagnostic only; no PCI inventory, POCL execution or GPU qualification. Current native distributions 3 targets/9 executables; no OCI, original five-tool packaging, historical attestations or equivalent provenance validated. Public reconstructed MIT 0.0.9 (new npm/MCP namespace) remains separate from historical old namespace.

P0: preserve original source examples and build static validation, historical expression syntax, lazy choose, builtins and repeat; explicit permission policy, structured results, check without executing, cooperative cancellation, configurable bounded budgets and MCP strict JSON. Do not silently change public 0.0.9 or weaken safety; stage compatibility and test rejected cases including dead branches. Restore lists with cumulative quota and no mutable aliasing. Add structured bounded traces and compiler-verified correction; retain no partial output. Validate all paths (reference, VM, isolated, WASI, C99, SDK, MCP) and distinguish compatibility from new design.
P1: original host SDK contracts, Rust compilation, frame arena with reproducible allocation/latency baseline; direct WASM and dynamic function compilation, constant folding preserving errors, direct C99 dynamic functions, safe JS BigInt adapter; differential oracle tests with original cases/limits where known.
P2: six platform targets and five tools, deterministic manifests, notices/license/authors/citation/provenance and offline packaging, OCI least privilege, real host execution and official SDK tests. No GitHub Actions per current user constraints; use local scripts. Preserve original founder attribution as supplied, MIT core license and separate private Professional; historic donation details should be verified before reactivation, no live Stripe changes.
P3: GPU PCI inventory and POCL qualification with physical GPU separately, benchmark all engines including startup/compilation and environment identity, fail-closed adaptive recommendation; no execution policy autoactivation without validated enforcement. Actual GPU acceleration, fully general native compilation, full modern stateless MCP, scientific/distributed/SQL structures, automatic AI correction and official legal registration remain objectives or partial in this excerpt, not proven complete.
Further history is needed to cover post-PR #39 developments, exact full grammar, tool schemas, opcode layouts, source spans, planner algorithm/data structures and later evidence. No new tests, deployment, public release or workflow in this audit.
