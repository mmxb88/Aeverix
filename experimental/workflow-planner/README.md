# Experimental bounded workflow planner

Independent Go research module, not a change to the released AEVRIX language, binary, MCP server, or Professional subscription. Base reference: 66d0381a16619bf53e8152d75c159c5804ce58c2. Existing core 0.0.29 already has a bounded scheduler, typed functions, a logical fuel budget and adaptive cgroup v2 worker planning. This prototype adds deterministic dependency planning before execution.

Build(tasks, workers, budget) validates the complete graph (1–32 tasks, up to 16 dependencies/task, 1–4 concurrent tasks, identifier length at most 64 ASCII bytes, positive declared logical fuel per task capped at 1,000,000). It rejects unknown dependencies, duplicates, self-dependencies, cycles and aggregate budget overruns, without returning partial plans. Ready tasks are sorted and assigned to waves with barriers. Independent work can be grouped; this is not an optimal makespan algorithm. Example: collect → (analyze, check) → report; fuel allocations 2+4+3+1=10. Budget 9 rejects the plan. The cap is a research bound, not the core's runtime limit. Map each task to validated core limits and cap total fuel at the host policy before any execution.

No actual code execution, agents, credentials, network, cache of results, CPU/RAM enforcement, billing, or measured resource savings. Next: integrate with the existing scheduler and host authorization in a separate development version; refuse execution when planning or compilation fails, propagate dependency failure and cancellation, verify aggregate runtime budget, then expose only authorized capabilities through MCP. Benchmark versus sequential workloads before making performance claims. No public release or paid feature claim.

## Local validation
Linux amd64, Go 1.23.2, standard library only. Executed with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off: go test -race -count=1 -v ./... and go vet ./.... Six test functions passed; 200 deterministic generated DAG cases with 32 tasks each, plus 20 graph permutations. Go test reported 1.058s, including race instrumentation. Log SHA-256 812436d1999662620c329b9ec4b3c67672948cd7fb3f1ffe7fbd228796ccffd1. No full core regression: only the independent module was executed. No infrastructure change or expense.


## Execution layer and proposed core bridge

The experimental Execute API validates all programs and the graph before dispatch. Host policy (not agent input) controls worker count, declared aggregate logical fuel (at most 320,000; 10,000 per task), aggregate source bytes (256 KiB), per-program source (64 KiB), and aggregate output (64 KiB). An equal output allowance per wave is conservative; a task can be refused even when the total would fit with a different allocation. All later waves stop on failure or cancellation and partial results are withheld. Work already started is not rolled back. Dependency edges express ordering only, not automatic data transfer. Backend is trusted and must enforce the supplied limits. The proposed separate `corebridge` Go module connects to the repository's 0.0.29 core via Authorize, Check, DefaultLimits and Scheduler.RunBatchWithLimits. It is not part of the public MCP package. Two integration tests are authored but NOT executed: the complete core module is missing from the local checkout, and the actual `go test` attempt refused the missing replacement directory. On a complete checkout, run `cd experimental/workflow-planner/corebridge && GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -race -count=1 ./...`. Local independent module: 12/12 test functions passed, including 6 new execution tests with a simulated trusted backend and 200 generated DAGs from the prior tests. Go 1.23.2 Linux amd64, `go test -race -count=1 -v ./...` 1.080s and `go vet ./...` succeeded. Log SHA-256 `dc3d82ab7ecad083d07c67fd097e81682a33c7240cd635efbe90b302cf4879ed`. No real-core performance, actual agent execution, MCP integration or release claim. No changes to billing or infrastructure.


## Verified core bridge and experimental local MCP workflow

Recovered the retained 0.0.29 source archive from the owner's Library (SHA-256 `9acf4321404aac7af344d0b5cba24b5d45b378f89a3599a07743740fe5c2a63f`); all 132 entries reconstruct the exact Git tree `0a17b78a2e593905df86aefde6aad7916f609a4f` at PR #25 parent `75f782e18c2af64859d621cf4e4ea0d67a5f7a2d` (including executable mode on npm/launcher.cjs). All eight existing experimental runtime/test/module blobs match GitHub. The earlier missing-source blocker is closed. On Linux amd64 Go 1.23.2 with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off, `go test -race -count=1 -json ./...` in core produced 237 passing test/subtest events (74 top-level tests, four tested packages, three packages with no test files, zero failed or skipped test functions); go vet passed. Core regression JSONL SHA-256 `eed38f1d77de5d44209aefa34dba8b03f477c21171d7d71f7319c076628b8b33`. Independent planner 12/12, including 200 DAGs, rerun with race/vet; log `1e9bb96079dd23e3886d4b364a90703f677bb4de28a28590d292b0a21947c535`. Both actual core bridge tests pass; no longer simulated for these two tests.

Added a separate local stdio experimental MCP command `aevrix_workflow`, with the exact unchanged 0.0.29 strict JSON helper (blob `03fc08b91210d4c558b95804f29cec3ec39132b7`). Protocol 2025-11-25 and 2025-06-18 negotiation; initialize, initialized notification, ping, tools/list, tools/call. Request accepts only tasks with id, code, fuel and depends_on. Agent cannot grant emit, raise workers or set aggregate host budgets. Defaults: 1 worker, 10,000 declared logical fuel across the workflow, 64 KiB aggregate output, emit denied. Host may explicitly set --workers (1–4), --fuel (1–320000), --output-bytes and --allow-emit. Cooperative one-second execution context, not a hard CPU/RAM/wall-clock sandbox. Strict JSON rejects duplicate keys, invalid Unicode, unknown fields and null required values; failure returns generic tool error, no partial results. Dependency ordering only, not data passing. No remote listener, no credentials, no commercial entitlement check. Run from complete checkout: `cd experimental/workflow-planner/corebridge && go build -o aevrix-workflow-mcp ./cmd/aevrix-workflow-mcp`. Use absolute binary path in a local MCP client stdio config; for trusted demonstrations only, add `--allow-emit --workers 2` as host arguments. Tool arguments example: `{"tasks":[{"id":"x","code":"emit 6 * 7;","fuel":100,"depends_on":[]}]}`. The actual built subprocess returned 42 and four logical steps when explicitly granted; same input denied by default. Five new MCP test functions and both real-core bridge tests passed with race (7/7), go vet and build succeeded. Log SHA-256 `beeca149eabc3556b4052bbd4e20eb783f69653aaa3e7318395d6b1d82aeb83c`. Total 19 experimental top-level tests plus the 74 top-level core tests (237 including subtests). No official SDK integration or public MCP Registry publication, performance benchmark, licence integration, or new cost. Next: safe typed data binding, real multi-agent workflows and repeatable benchmarks before release.


## Experimental typed dataflow

New local tool `aevrix_dataflow` supplements the existing order-only workflow tool. Each task emits exactly one signed int64 or boolean, declares `output_type` (`int` or `bool`) and `bindings` (array of `{name,from}` referring to direct dependencies only). Names are restricted ASCII `input_` identifiers. Real structured bytecode results preserve exact signed integer values as decimal strings. Raw emitted text is never inserted as code: validated typed values are encoded into bounded canonical literal `let` prefixes, whose instructions count against task fuel. Placeholder static checks precede dispatch; actual sources are rechecked. Per-binding worst-case source reservation, host aggregate declared fuel, output limits, wave barriers and permission checks remain. Failure/cancellation withholds all results; already-started pure programs are not rolled back. Strings, lists, multiple emitted values, external I/O and agent API invocation are not supported in this mode. No hard OS isolation claim. Default emit denied; host explicit `--allow-emit` required. Example tool arguments: `{"tasks":[{"id":"a","code":"emit 6;","fuel":100,"depends_on":[],"output_type":"int","bindings":[]},{"id":"b","code":"emit input_a * 7;","fuel":100,"depends_on":["a"],"output_type":"int","bindings":[{"name":"input_a","from":"a"}]}]}`. Actual compiled stdio process yielded typed integer 42 with permission, and refused the identical call without it. Linux amd64 Go 1.23.2: 14/14 bridge and MCP test functions passed (7 newly added, 7 previous), 12/12 planner tests rerun with race detector (26/26 total), go vet and binary build succeeded. Bridge/MCP log SHA-256 `cec1eaec4602ae54608c13fa13b43e0cb52dd21afb81f06c018c3c585ef9e923`. Core sources unchanged; full core suite was not rerun in this step. No official SDK verification, performance benchmark, public publication or commercial deployment. Next: typed string/list bindings with a non-source data interface, and representative software workflow benchmarks. No fees or infrastructure changes.


## Experimental native typed workflow

Added isolated `experimental/workflow-planner/nativecore`, a snapshot of the exact 0.0.29 tree `0a17b78a2e593905df86aefde6aad7916f609a4f` with two new Go files and one modified checker; all other snapshot files remain identical (including historical packaging metadata and test logs, which are not new release evidence). The experimental bridge uses this local module; released reconstruction/0.0.29 and public MCP are unchanged. `CheckBound` verifies typed main-program inputs and host emit permissions; `RunBoundContext` injects native immutable values into a fresh VM environment rather than generating source. Exactly one matching payload per value, canonical signed int64 decimal strings, bool, UTF-8 strings, and integer lists up to 256 elements. Binary strings, arbitrary objects and nested lists are refused. 16 bindings and 64 KiB aggregate input payload/name accounting per task; one logical fuel unit per binding; imported list elements count toward cumulative list budget. Functions require explicit arguments. No partial output on error. Added `ExecuteTyped` and local MCP `aevrix_typedflow`, using the same bounded direct-dependency graph, host-only permission and output policy. Legacy `aevrix_dataflow` (scalar schema) and `aevrix_workflow` remain compatible. Typed values returned as core tagged unions (int decimal string, bool, string or ints array of decimal strings). Test subprocess retained 9007199254740993 exactly, computed 42 from a list, and passed `é; emit 999;` as text without executing it; default permission refused. Example task: `{"id":"a","code":"emit ints(6,7);","fuel":100,"depends_on":[],"output_type":"ints","bindings":[]}`; a dependent task can use `emit at(input_a,0)*at(input_a,1);` with direct binding `{ "name":"input_a", "from":"a" }`. Linux amd64 Go 1.23.2: `go test -race -count=1 -json ./...` in nativecore passed 242 test/subtest events (79 top-level; 5 newly added); `go vet ./...` passed; log SHA-256 `df2f9e12940e0b557af80ad8c5aa8b447393705b9f9efc0c67249f420ee4b149`. Experimental planner and bridge/MCP: 31/31 top-level tests with race (5 newly added; 26 prior rerun), go vet and build succeeded. Bridge/MCP log SHA-256 `a358c5f36e115c06dc9719fc8bb55b6156f31855da0d342100278ac5bb9e8e67`; planner log `3c0ecbf1fc55ced361f7c7e475255472b93f7e5356fc95145ea1142ff71f4c56`. No hard physical memory/CPU isolation, official SDK interoperability, token or latency savings, commercial entitlement or release claim. Next benchmark realistic workloads and add explicitly bounded records and host capabilities after security review. No Stripe or Render changes or added expense.


## Experimental named record workflows

Added `corebridge.ExecuteRecords`: each program declares 1–16 named fields in emit order, each using the existing int64, bool, UTF-8 string or integer-list tagged value. Explicit native field bindings address named fields of direct dependencies; schema/duplicate/name/reference checks and consumer type checking run before execution. Emitted count/types are checked at runtime. The same source, fuel, output, native input bytes/list limits, host emit permission and cancellation semantics apply. No nested records or new first-class language object syntax; this is a Go host-level structured workflow API, not yet exposed via MCP. The real invoice workflow emits quantity, price, note and integer list, calculates 42, preserves integer 9007199254740993 and injection-like text verbatim, and validates the total. New tests reject invalid schemas and bindings, incorrect output count/type, binary strings, runtime faults, consumer type errors, budget violations and cancellation without partial records. Linux amd64 Go 1.23.2, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off: 24/24 bridge/MCP top-level tests (5 new) and 12/12 planner tests (36 total) with race detector; go vet and existing MCP build succeeded. Bridge/MCP log SHA-256 `a6334663bcfc55fa91033d40949a5bdef03c0002b9b77355f0e79be2e45043d5`, planner log `0df6b649704b9a111cf24bcc09d41155f2f50f9e282e2bd6600f3b94706819d5`. Neither core tree changed; native core suite not rerun in this step. No MCP record exposure, nested structures, official SDK interoperability, performance benchmark, commercial entitlement or public release yet. Next: expose named record workflow under strict MCP validation, then benchmark realistic pipelines. No new fees or Stripe/Render changes.


## Named record workflows through local MCP

The experimental stdio server now lists four tools, including `aevrix_recordflow`. Each task requires `id`, `code`, `fuel`, `depends_on`, `fields` (1–16 `{name,type}` objects in emit order), and `bindings` (0–16 `{name,from,field}` objects naming direct dependency fields). Types remain int, bool, UTF-8 string and ints; flat records only. The strict transport refuses unknown or duplicate keys, null required fields, unsupported types, fractional fuel and caller attempts to alter host permissions. The existing record engine checks field schemas, types, budgets, and cancellation and returns no partial records. Explicit host `--allow-emit` remains required. Example: task `invoice` with `emit 6; emit 7;`, fields `units:int, price:int`; dependent task `total` with `emit input_units * input_price;`, field `amount:int`, bindings `{name:input_units,from:invoice,field:units}` and `{name:input_price,from:invoice,field:price}`. Returned structuredContent includes records, waves and declared_fuel. An actual compiled stdio subprocess negotiated initialization, listed four tools, returned amount 42, exact int64 9007199254740993 and verbatim `é; emit 999;` with host permission, and withheld structured results without permission. Linux amd64 Go 1.23.2 offline: 28/28 bridge/MCP top-level tests (four new), 12/12 planner tests (40 total) with race detector; go vet and binary build passed. Logs SHA-256 `8bff4ef69a644aca2dbbc76009a967846efd98d8c29ac83a364a66d849e7320b` and `9a77054b893b6ce398f08f72e859a15fd56ad4db81261770eb1d54601b7b88b4`. Neither core tree changed; full nativecore suite not rerun in this step. No native record syntax or nested objects, official SDK verification, performance benchmark, public release, Stripe/Render change or expense.


## Experimental standard-library list reductions

Native language builtins `list_sum(xs)`, `list_min(xs)`, `list_max(xs)` accept `ints` and return checked signed int64. Sum of an empty list is zero; min/max of an empty list fail. Sum proceeds in list order and rejects intermediate overflow even if a later value would bring it into range. Every visited element consumes one additional logical fuel unit and is cancellable at that boundary in Go; trace events are `list_element`. Go reference, bytecode VM, bound inputs, and generated C99 VM support the same operations. Direct C99/WASM subset does not support them. The three new builtin names become reserved in the experimental core, so existing user declarations with these names require renaming. No public core 0.0.29 changes. Example `let xs=ints(6,7,29); emit list_sum(xs); emit list_min(xs); emit list_max(xs);` gives 42, 6, 29. Real compiled `aevrix_recordflow` subprocess produced the same named results from a native dependency list; default emit permission denied.

Validation Linux amd64 Go 1.23.2, offline: 254 passing core test/subtest events (82 top-level, 3 new top-level and 9 new subtests), 40/40 planner/bridge/MCP tests, race detector and go vet passed across all three modules. Core log SHA-256 `14050d5dec5a29b7880bf00bf853359ae33e04239128331f54458e27cf773c5d`, bridge `82051f2e70244090f6cb36f4addb1c21dff17df457936d469ce45dc7b71ad320`, planner `610a93dd755579450e688747686c9f112dcff4748ad7761cb7ebe19d5f940c11`. Reproducible targeted C99 check: in nativecore `go build -o /tmp/aevrix-native ./cmd/aevrix` and `go build -o /tmp/aevrix-c99 ./cmd/aevrix-c99`, then `python tests/reductions_smoke.py /tmp/aevrix-native /tmp/aevrix-c99`. Actual 140 exact stdout/stderr/exit comparisons across 10 source cases, 7 fuel budgets, GCC and Clang, 20 strict C99 UBSan builds; log SHA-256 `132c0e529fd5bd031e3472ca387773abeb5b39b3f7826b136068185a5a1bd5b4`. These are correctness tests, not measured performance gains. Nested native objects still pending; chose bounded standard-library operations first. No public release or infrastructure/billing change.


## Experimental standard-library list search

`list_index(xs, target)` returns the zero-based index of the first equal signed int64, or -1 if absent; `list_frequency(xs, target)` returns the total number of equal elements (zero for empty or absent). Both consume one extra logical fuel unit per visited element with Go cancellation/trace support. Index stops at the first match, frequency scans all elements. Reference interpreter, bytecode VM, native bound inputs and generated C99 VM agree; direct WASM/C99 subset remains unsupported. New builtin names are reserved only in the experimental core. Example: `let xs=ints(6,7,6,-3); emit list_index(xs,7); emit list_frequency(xs,6);` emits 1 and 2.

Validation: Linux amd64 Go 1.23.2 offline, 266 passing core test/subtest events (85 top-level, 3 new top-level and 9 new subtests); 28/28 bridge/MCP and 12/12 planner tests, race detector, go vet and build passed. Logs SHA-256 core `8151b753bf4260f645199c19762435252d745e2320646b668f192875fa587902`, bridge `62dd1f0f75079b4418d7d8e492c23e3faacc511bc2309d53f67e5985074cafc8`, planner `762ef7299f02a5b6e011001ca931d803a97685cf57ee769f661e3974f5c634c8`. `tests/search_smoke.py` and `tests/reductions_smoke.py` each passed 140 exact exit/stdout/stderr comparisons and 20 strict UBSan builds (GCC/Clang), using the newly built Go CLI and C99 generator as arguments. New search log SHA-256 `4bc626efe9f7d7c4e1a3e4b4f06bf665182797368f0890b15795defdb4c6d8d2`, reductions regression `132c0e529fd5bd031e3472ca387773abeb5b39b3f7826b136068185a5a1bd5b4`. Actual compiled MCP recordflow subprocess transferred a native list and returned index 1 and frequency 2 under host grant; default permissions denied without partial results. No nested objects, performance benchmark, public release, billing or infrastructure change.


## Experimental bounded Unicode text operations

`text_rune_count(s)` counts Unicode code points, not bytes or grapheme clusters; `text_rune_at(s,i)` returns the integer code point at zero-based index i. Both strictly validate the entire UTF-8 input, including the suffix after a requested index, and charge one additional logical fuel unit per decode attempt. Invalid UTF-8 and out-of-bounds indices fail; Go cancellation and trace (`text_rune`) apply at decode boundaries. `len(s)` still counts bytes. No normalization, locale collation or grapheme segmentation. Example `let s="é🙂a"; emit len(s); emit text_rune_count(s); emit text_rune_at(s,1);` returns 7, 3, 128578. Newly reserved names affect only experimental core. Reference, bytecode, native bound inputs and generated C99 VM supported; direct WASM/C99 subset pending.

Actual Linux amd64 Go 1.23.2 offline validation: 281 passing test/subtest events (88 top-level, 3 new top-level and 12 subtests); three CLI packages have no test files, no test functions skipped. Bridge/MCP 28/28 and planner 12/12. Race detector, go vet and builds succeeded. SHA-256 logs: core `0f2232e384a2d2f2470fac0efcfd71adcec393f56ef2859a513da34b606b16cd`, bridge `6d803353fdb577c4fee2a6cf2622ddcfa4abcfd0821b1424e2b2809d04cafcc8`, planner `4fe7e22d93c52f614db1311c16065c8a95d9752bfce8915e7f0bdd513fc3e52b`. `tests/text_smoke.py` passed 168 exact exit/stdout/stderr comparisons and 24 strict sanitized GCC/Clang builds; prior search and reductions suites reran with 140 comparisons and 20 builds each (448 comparisons, 64 builds total). Text log `bb2813326fc0b0ad16ef555f9ee065eb63160661f71607933f0196030b035d70`. Actual compiled MCP recordflow process transmitted native UTF-8 text and returned code point count 3 and point 128578 with explicit host permission; default denied, no partial results. No new performance measurement, nested objects, public release or changes to Stripe/Render.


## Measured workflow compilation optimization

`PrepareBound` retains the bytecode already generated by static checking, plus a private copy of the authorized input schema. Typed and record workflow preflight prepares each task once, retaining the immutable program for that workflow only; execution checks the exact input schema, value validity, fuel/list/output budgets and cancellation against a fresh VM. The legacy `RunBoundContext` also avoids its extra compilation. No cross-request cache, arbitrary bytecode loader or permission grant from agent input. Host must prepare again if policy changes. This trades retaining preflight bytecode until workflow completion for fewer repeated allocations; no hard RSS reduction is claimed. Three new core tests verify immutable schema, host authorization, nil/zero handles, invalid inputs, limits, cancellation and 64 concurrent executions with three fuel settings against the normal bound path.

See [benchmark evidence](BENCHMARK-PREPARED.md) for methodology, raw samples and exact baseline. Medians of five alternating local trials per variant: records 124171 -> 72458 ns/op (-41.65%), 105176 -> 49134 B/op (-53.28%), 1021 -> 500 allocs/op (-51.03%); typed 92565 -> 64890 ns/op (-29.90%), 81465 -> 39326 B/op (-51.73%), 811 -> 400 allocs/op (-50.68%). End-to-end Go host workflows, not MCP transport, LLM tokens, CPU utilization, whole-process RAM, or cloud bills. Linux amd64 Go 1.23.2, AMD EPYC 9V74, GOMAXPROCS=2, cgroup quota 4 CPUs and memory.max 4 GiB; shared environment. 284 passing core test/subtest events (91 top-level, 3 new); bridge/MCP 28/28 and planner 12/12; race/vet/build succeeded. Log SHA-256 core `02f8bf83d886bba4b6c7016fa2bc0d26d7cc2aa17065f50c699f1f73a4e2322f`, bridge `88a43c8fc9743c13e29a93165222bd5adbc3d466887749d2464cf81b78194db7`, planner `a1f692b1bf1ba717a9dcd2c5fd49f4bde25e3decb50dfe192199215b3f98bfd8`. Real compiled MCP recordflow returned 42 from bound list; denied without explicit host grant. C99/WASM suites not rerun separately (no generated target changes). No public release, nested objects, Stripe/Render change or new expense.


## Experimental adaptive MCP workflow admission

Host opt-in `--adaptive-workers --workers 4` samples existing `core.SystemResources()` once before planning each valid tool call when the host ceiling exceeds one. All four workflow tools use the smaller of host ceiling and `core.AdaptiveWorkers` (visible cgroup v2 CPU quota, GOMAXPROCS, finite memory headroom). Unknown evidence falls back to one worker. The existing 32 MiB reserve plus 32 MiB per worker is a heuristic, not measured physical usage or reservation. Sampling is per request, not continuous within a workflow; fixed worker count remains default and the single-worker path skips sampling. The host's fuel, total output limits and permissions do not change; the existing division of output across waves can change per-task allowances when wave width changes. Agent arguments cannot override host policy. No host metrics exposed to callers. No new dependencies, OS sandbox or cross-platform resource detection; non-Linux or unsupported mounts conservatively use one worker. Actual Linux amd64 Go 1.23.2 offline tests: bridge/MCP 31 top-level tests and 4 subtests (35 pass events), planner 12 top-level (43 total top-level, 47 events); 3 new test functions and 4 subtests; race detector, go vet and build passed. SHA-256 bridge log `26d65402747a29854c6555597935073698363630b03438ab087c5b8e7ea9f64e`, planner `20f994a92db76f2faf586408f8fdfb664deae7e3a0658379b55e7135586d0d29`. Actual compiled stdio recordflow, three independent tasks, host ceiling four, visible Linux cgroup quota four CPUs and memory.max 4 GiB: with adaptive flag GOMAXPROCS=1 gave waves [[a],[b],[c]], GOMAXPROCS=2 gave [[a,b],[c]]; without flag at GOMAXPROCS=1 gave [[a,b,c]]. Every granted task returned 42; without host emit permission result denied. Lower memory headroom and unknown readings tested with injected samples, not by real pressure. Both core trees unchanged; full core/C99 suites not rerun this step. No measured RAM/CPU savings, cloud validation, public release, billing or infrastructure change. Next: measure sampler overhead and peak memory, then evaluate wave-level adaptation with stable per-task output budgets.


## Lower-allocation resource sampling and real MCP peak RSS

The experimental bounded system reader now uses a fixed local buffer while preserving fresh reads, the 8192-byte bound and worker policy. Five alternating trials show 10288 -> 4768 B/op (-53.65%) and 60 -> 46 allocs/op (-23.33%); median latency 40963 -> 41548 ns/op (no demonstrated speedup). Fifteen real MCP subprocess runs, 7500 recordflow requests and 60000 verified task results; adaptive stdout identical before/after. Median maximum process RSS 8888 -> 8816 KiB; fixed candidate 8848 KiB; overlapping ranges, no reliable physical RAM saving. See [raw samples and reproduction](BENCHMARK-RESOURCES.md). 286 core test/subtest passes, 35 bridge/MCP and 12 planner; race/vet/build passed. Public core unchanged; no separate C99/WASM rerun, mid-workflow adaptation, cloud validation, commercial deployment or new expense.


## Experimental host-only adaptive dispatch

The planner supports opt-in `WithWorkerLimit(ctx, callback)` to reduce dispatch width between batches while retaining logical wave barriers and the original per-task output allowance. Default fixed policy unchanged. The host callback is not wired to MCP or live system sampling yet. Five targeted tests and two subtests passed under race detection in an isolated planner module; 32 ceiling combinations checked. Existing regression and real-core/MCP tests remain required. See [adaptive dispatch evidence](BENCHMARK-DISPATCH.md) for raw samples, limitations and reproduction. No RAM, latency, token or cost savings claimed; no public release or billing/infrastructure changes.


## Opt-in live resource dispatch

New host adapter `corebridge.WithAdaptiveDispatch` passed three targeted tests against the recovered real 0.0.29 engine and exact experimental sampler, including changing simulated headroom and a real Linux sample. Proposed separate `--adaptive-dispatch` flag wires all four experimental MCP tools to the adapter; existing fixed and admission-only modes remain unchanged. Full nativecore/bridge/MCP regression and the new MCP transport test remain unexecuted. Short-workflow live sampling is materially slower in the targeted benchmark; no speed or physical-memory saving claimed. See [raw evidence and limitations](BENCHMARK-DISPATCH-LIVE.md). Do not release before full validation.


## Bounded sample reuse (host API only)

The optional `corebridge.WithAdaptiveDispatchInterval` API reuses the last worker recommendation for 0–100 ms in a fresh workflow context (zero retains fresh sampling). Tested 10 ms: five alternating rounds of 32 short tasks, cached vs fresh median latency -36.24%, samples -87.5%, allocated bytes -5.11%; cached still +15.03% latency vs fixed. Five new and three prior targeted tests passed with race/vet against the reconstructed 0.0.29 engine. Actual pressure was not imposed; the bounded stale observation can miss new pressure. No new MCP flag or production defaults. See [raw samples and limits](BENCHMARK-DISPATCH-INTERVAL.md). Full nativecore/MCP validation pending.


## Compilation cache contention

The experimental source-only cache now separates compilation from LRU metadata locking; hits and Stats can proceed during a miss, with one compilation active per cache and existing capacity limits. Targeted recovered core: 240 pass events with race/vet, including three new tests. Five alternating rounds: warm lookup median 4129 -> 57.18 ns under concurrent unique compilation; full-batch timings overlap. No whole-engine latency or RAM saving claimed. Full experimental regression and bound-program cache remain pending. [Reproducible evidence](BENCHMARK-CACHE-CONTENTION.md).


## Bounded typed-program cache

Opt-in host-owned BoundCache keys immutable prepared programs by exact source, canonical input schema and host permissions. Capacity is bounded by retained keys and instructions, not total RAM. Three new tests and 243 total pass events on a partial reconstructed core with race/vet; full branch and MCP not validated. Five alternating warm-hit trials: 10150 -> 1292 ns/op, 7153 -> 816 B/op, 67 -> 11 allocs/op. No overall speedup, RSS or cloud-cost claim. [Benchmark scope and reproduction](BENCHMARK-BOUND-CACHE.md). No MCP or commercial integration.


## Host-owned workflow cache integration

Opt-in `--bound-cache` for local MCP sessions and `WithBoundWorkflowCache` for Go hosts enable bounded typed/record prepared-program reuse; default off. 243 core test events and 12 targeted bridge/MCP tests passed against partial reconstruction, including exact experimental typed-input implementation. Five alternating warm two-task benchmark trials: typed 53726 -> 30412 ns/op and 17196 -> 5673 B/op; record 57537 -> 36669 ns/op and 19212 -> 7681 B/op. 5000 real stdio calls matched responses with/without cache; four unauthorized calls denied. Full branch regression and peak RSS/cloud measurements pending. [Benchmark and reproducibility](BENCHMARK-WORKFLOW-BOUND-CACHE.md).


## Inline task execution

Typed and record waves now execute one task on the caller and join at most n-1 additional goroutines. Targeted race/vet and 5000 real local MCP smoke calls passed; full experimental regression pending. Eight-task warm-cache benchmarks at one worker: median typed 85348 -> 23921 ns/op, record 124553 -> 34290 ns/op. Four-worker timing overlaps. Five paired 1000-call MCP runs: peak RSS medians 8800 -> 9008 KiB; no physical RAM saving established. [Measurements and reproduction](BENCHMARK-INLINE-WAVE.md).


## Host-configurable cache capacity

BoundCache.SetMaxEntries changes retention from 0–16 at runtime; MCP `--bound-cache-entries` sets initial capacity with `--bound-cache`. Default unchanged. Two new core tests, targeted race/vet and MCP build passed on partial reconstruction. 1800 real MCP calls across capacities 0/4/16: identical output; median RSS 8688/8760/8504 KiB and elapsed 0.10/0.10/0.06 s on a 12-source corpus. Smaller retention did not reduce peak RSS. [Measurements and limits](BENCHMARK-CACHE-CAPACITY.md). Full branch validation pending.


## Optional cache pressure control

Host flag `--adaptive-cache` requires `--bound-cache`; starts at zero, lowers retention immediately at observed headroom thresholds and requires three consecutive matching favorable observations to restore capacity. Shares admission sampling with adaptive workers where applicable. Thresholds are heuristics, not hard memory limits. Three new tests and 5000 real MCP calls passed on a partial reconstruction; median 500-call elapsed 86.123 ms fixed / 139.579 ms adaptive. No RSS savings established, default off. [Evidence and reproduction](BENCHMARK-CACHE-PRESSURE.md).


## Optional shared resource observation window

Host flag `--resource-sample-interval=10ms` enables bounded reuse across adaptive worker, dispatch and cache decisions (0–100 ms, default 0). Cache recovery counts distinct observations only. Four new tests, 20 targeted test passes and 5000 MCP calls with identical paired output on partial reconstruction; median 500-call elapsed 148.965 -> 99.409 ms. New pressure may be detected later; no RSS saving established. [Evidence and reproduction](BENCHMARK-RESOURCE-WINDOW.md). Full branch regression pending.


## Exact-commit local validation gate

Run from a local complete Git clone on Linux/WSL2 with Go 1.23+, Python 3, GCC, Clang and GNU time. No hosted runner, dependency downloads, release or billing action is required.

```sh
python3 experimental/workflow-planner/validate_branch.py --repo . \
  --commit 08ed3c79cc63831527455302dfcb0b71da1cb04b \
  --output /tmp/aevrix-validation-08ed3c79
```

The validator extracts only the exact committed experimental tree, verifies every Git blob, runs all three Go modules with race detection and vet, builds three binaries, and runs the experimental C99 parity and MCP cache/resource regression harnesses. It fails closed on missing tools, source mismatch, failed tests or timeout, and records per-step logs and SHA-256 manifests. The output must be a new directory outside the clone. A successful report is a local regression result for this scope, not cloud validation, full release acceptance, official SDK compatibility, or a physical RAM saving. Full experimental branch execution is still pending; do not merge or release on the basis of the validator alone.


## Bounded Linux mount-table compatibility

The experimental sampler supports larger conventional cgroup v2 mount tables via a bounded fallback while preserving the existing small-file allocation median. See [local evidence and limitations](BENCHMARK-MOUNTINFO.md). Cloud and full-branch validation remain pending.


## Alternate cgroup v2 mount discovery

The conventional path is retained; a bounded fallback handles a single alternate full-root cgroup2 mount. [Synthetic compatibility tests and local benchmark](BENCHMARK-ALTERNATE-MOUNT.md). No cloud or RSS claim.


## Lower-allocation conventional mount parser

The conventional cgroup mount parser rejects nested mounts and avoids per-line field slices. Local reconstructed benchmark: 4768 to 2528 B/op, 46 to 32 allocs/op; latency ranges overlap. [Evidence and limitations](BENCHMARK-MOUNT-PARSER.md). Full branch and RSS validation pending.


## CPU metric and unified membership parsing

The experimental sampler avoids two parsing allocations per consultation and rejects ambiguous unified membership. [Local evidence and limitations](BENCHMARK-MEMBERSHIP.md). No latency or physical RAM gain claimed.


## Conservative legacy cgroup v1 fallback

Experimental 64-bit Linux v1 CPU/memory discovery when v2 mount discovery fails. [Scope and synthetic test evidence](CGROUP-V1.md). Actual v1 and full branch validation pending.


## Paired process resource benchmark

[Offline RSS/CPU comparison, reproduction and limitations](BENCHMARK-PROCESS.md). Harness fixture tests passed; real AEVRIX binary comparison pending.


## Direct historical sampler comparison

300000 verified real local resource calls, five paired trials: 10288 to 2480 B/op (-75.89%), 60 to 30 allocs/op (-50%). Peak RSS and timing ranges overlap; no reliable physical RAM or speed improvement. [Raw samples, source identities and reproduction](BENCHMARK-SAMPLER-HISTORY.md). Sampler-only comparison on a common reconstructed 0.0.29 module, not full engine or MCP validation.


## Ordinary cache metadata reuse

Reuse evicted LRU metadata without mutating compiled programs. Local eviction microbenchmarks: 88 to 8 B/op metadata-only; 2867 to 2787 B/op real compilation. [Evidence and limitations](BENCHMARK-CACHE-NODES.md). No peak RSS claim.

## Typed cache metadata reuse

Experimental BoundCache reuses evicted LRU metadata and clears evicted keys/program references. Synthetic stub-compiler benchmark: 256 to 144 B/op, 7 to 5 allocs/op. Actual native compiler and full branch validation pending. [Evidence and reproduction](BENCHMARK-BOUND-CACHE-NODES.md). No RSS claim.

## Bounded typed schema keys

Stack-local canonical schema encoding with exact source/schema/policy matching. Isolated warm-hit benchmark: 192–3264 to 0 B/op across 1, 4 and 16 maximum-length names; native validation and RSS evidence pending. [Evidence and reproduction](BENCHMARK-BOUND-SCHEMA.md).

## Canonical integer input decoding

Bounded local decimal formatting replaces an allocated string on native integer decoding. Isolated helper: 400018 differential cases, median 12 to 0 B/op, 46.42 to 35.94 ns/op. [Evidence and limitations](BENCHMARK-NATIVE-INT.md). Full engine and RSS validation pending.

## Prepared native input decoding

Prepared execution avoids the duplicate schema map and validates against its immutable schema during decoding. Isolated decoder evidence: 680 to 344 B/op for one input and median 2545 to 1336 B/op for sixteen inputs. [Evidence and reproduction](BENCHMARK-PREPARED-DECODE.md). Full engine and RSS validation pending.

## Native engine profiling gate

[Offline CPU and heap attribution](PROFILE-ENGINE.md) for the validated Linux reference, with separate CPU and allocation profiles. Tool tested on a real synthetic Go benchmark; actual AEVRIX profiling pending. Not a physical RSS benchmark.

## Native object foundation

Internal immutable bounded nested objects with exact path lookup. Four isolated race-enabled tests passed; five lookup samples displayed zero allocations. No language or MCP integration yet. [Design, evidence and remaining gates](NATIVE-OBJECTS.md).

Recursive typed object schemas: canonical internal keys, exact recursive matching and bounded construction. Eight isolated race-enabled tests passed; matching benchmark median 23 ns, zero allocations. See [object research notes](NATIVE-OBJECTS.md). No syntax or VM integration yet.

Object research: cumulative logical accounting infrastructure and static schema path resolution. Twelve isolated race-enabled tests passed; static two-segment lookup median 35.90 ns with zero allocations. [Evidence](NATIVE-OBJECTS.md). Not yet integrated into VM or parser.

Record result assembly: exact byte accounting and a single sized output buffer. Isolated component benchmark for 16 fields: 1128 to 288 B/op, 21 to 1 allocations/op. [Evidence and limitations](BENCHMARK-RECORD-TEXT.md). Full bridge and process validation pending.

Compact wave staging for typed and record flows: combine input and result slots, omit empty binding maps and size nonempty maps. Isolated modeled staging allocations fell across 12 scenarios; parallel latency mixed. [Evidence and limitations](BENCHMARK-WAVE-SLOTS.md). Full native validation pending.

Record schema metadata reuse: remove duplicate field maps in ExecuteRecords; bounded exact lookup in copied declarations. Isolated validation plus lookup scenarios measured 0 B/op versus 336–1208 B/op. [Reproduction and scope](BENCHMARK-RECORD-SCHEMA.md). Full native validation pending.

Bounded typed/record binding validation: reuse copied declarations instead of temporary name/dependency sets. Isolated 16-binding validation measured 2014 to 0 B/op; small cases already allocated zero. [Evidence and limitations](BENCHMARK-BINDING-CHECKS.md). Full validation pending.

Typed integer list text assembly: remove intermediate joined strings; isolated 256-element formatting 9728 to 4864 B/op, 2 to 1 allocations/op. [Evidence and reproduction](BENCHMARK-TYPED-LIST-TEXT.md). Full integration validation pending.

Object research: standalone bounded recursive schema grammar, canonical round trips, exact typed matching and limit checks. Local 126452-input fuzz run passed. [Evidence and scope](NATIVE-OBJECTS.md). Main program syntax and VM integration pending.
