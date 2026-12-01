# Experimental indexed equijoin

Independent research continuation of 62e3b31c607aa3658f56033f69938ddd075f650d. Retains the nested-loop reference unchanged and adds a private hash-index alternative. Index keys are exact scalar int64/bool/string values; bounded 64-entry map and fixed right-position chains preserve left-major/right-minor ordering including duplicates. No map iteration. Full logical object charges and item/node/byte limits remain identical on successful results; errors and cancellation discard trial object debits. Fuel remains consumed on failure. New fuel model is intentionally different: 2(L+R)+3M on success, where L/R are input sizes and M is output matches. For 64x64 disjoint inputs, expected 256 instead of 4224 units; for 64x64 with 64 matches, 448 instead of 4352. For small inputs index overhead can exceed nested-loop work. These are derived logical counts, not runtime benchmarks or CPU/RAM savings. Hash costs depend on key sizes and Go map implementation; no worst-case linear CPU guarantee. No automatic dispatch, engine integration, public API or MCP change.

## Validation plan (not executed)

Four targeted tests: 450 seeded parity cases against reference (including empty lists and overflow of match count), exact fuel and 64-result bounds, atomic budget/cancellation, 640 concurrent joins. Additional distinct microbenchmark to compare both algorithms, allocations and timing on identical 64-row inputs; not a repetition of earlier cache benchmarks. This candidate has NOT been compiled or tested here. No performance claims. Keep VM 21db228 first. Do not start another PC job until existing queue permits it and the exact SHA is separately approved under the existing offline WSL2 relay, four locks, nonprivileged UID, CPU 150%, RAM 1280 MiB.

From experimental/workflow-planner/nativecore:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectIndexedJoin' .
go vet ./...
go test -run '^$' -bench '^BenchmarkNativeObjectIndexedJoin64$' -benchmem -count=5 .
```
Then full original validator at approved SHA before integration. Benchmark is new and optional after successful correctness tests; retain raw outputs and do not infer a real speed gain from fuel counts. No hosted runner, fees, merge or changes to commercial services.
