# Resource sampling allocation and process peak RSS experiment

Baseline commit a4665f89663168c64477f35ffd76e4dee7a73cf5; exact local baseline nativecore tree 205ac652e6b6a62a20022e8fe49b48588833786b and corebridge tree 88c530ee3ba29fb5408a7e7773d457a0e3e9c870 matched GitHub. Candidate nativecore tree 2649fcbc63a283e41224d1d91569f6ece2135b37, corebridge 98572e941b87fd2a2eaf6a1ba0619871af59a812. Go 1.23.2 linux/amd64, AMD EPYC 9V74, GOMAXPROCS=2, visible cgroup v2 cpu.max 400000 100000, memory.max 4294967296. No cloud or LLM tests. Shared environment.

The bounded reader uses a fixed 8193-byte local buffer instead of io.ReadAll and io.LimitReader; handles short reads and EOF, rejects oversize and no-progress reads, preserves the 8192-byte limit and whitespace semantics. No stale cache or changed worker policy. Go escape analysis did not report the buffer moved to heap. New tests cover empty/trimmed/exact-limit/oversize/missing files and 256 independent concurrent reads.

## Sampler microbenchmark

Copy the identical resource_bench_test.go to the baseline nativecore directory, then alternate baseline/candidate five times, in their nativecore directories:

    GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkSystemResources$' -benchmem -benchtime=300ms -count=1

| Trial | Before ns/op | After ns/op | Before B/op | After B/op | Before allocs/op | After allocs/op |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 46174 | 39382 | 10288 | 4768 | 60 | 46 |
| 2 | 37862 | 42001 | 10288 | 4768 | 60 | 46 |
| 3 | 38948 | 42769 | 10288 | 4768 | 60 | 46 |
| 4 | 41207 | 41548 | 10288 | 4768 | 60 | 46 |
| 5 | 40963 | 39354 | 10288 | 4768 | 60 | 46 |
| Median | 40963 | 41548 | 10288 | 4768 | 60 | 46 |

53.65% fewer cumulative bytes allocated, 23.33% fewer allocations; median sampling time 1.43% higher, overlapping samples. No reliable speedup. Log SHA-256 before f61aadbff5a365df36f200dd3aa6ab5189517e27a89ee3f27cb058432ea435a7; after 851440ced7be0cfb3e4365150d0ba3dd6aaa0b3abe8b8680ffe239342f34b76a.

## Real MCP subprocess peak RSS

Build baseline and candidate binaries from their corebridge directories with offline Go, then run candidate corebridge/resource_peak.py with the two absolute binaries. GNU /usr/bin/time reports maximum resident set in KiB. This harness expects the conventional visible Linux cgroup with sufficient memory for two workers and GOMAXPROCS=2. Five triples, 500 recordflow requests per process, eight independent tasks per request, 42 verified per task; total 7,500 successful requests and 60,000 task results. Adaptive mode uses waves of two; fixed mode waves of four. Adaptive baseline/candidate stdout matched byte for byte on all runs.

| Trial | Before adaptive KiB | After adaptive KiB | After fixed KiB |
|---|---:|---:|---:|
| 1 | 8936 | 8992 | 8916 |
| 2 | 8888 | 9040 | 8672 |
| 3 | 8872 | 8816 | 8848 |
| 4 | 8992 | 8720 | 8792 |
| 5 | 8860 | 8696 | 8960 |
| Median | 8888 | 8816 | 8848 |

All adaptive stdout SHA-256 5ca77ae5541c859e4888e293f15929508ab4da906827d8d89438b8c0dccbb69e. Peak log SHA-256 a98775ed0669508a437bd5a2d566ab072901fc3b848bb3e9788c74cd21726e40. The overlapping peak RSS ranges do not establish a reliable physical memory saving, nor a reliable advantage of adaptive over fixed mode. Workload is small/synthetic; this is per-process peak RSS, not whole cgroup, live heap, energy or cost. Raw samples above, not full logs.

## Regression

286 core pass events (93 top-level, 2 new), 35 bridge/MCP pass events (31 top-level, 4 subtests), 12 planner top-level, race detector and vet on all three modules; MCP build passed. No failed test functions. Core log SHA-256 b586e780bdf12929d01ef6e7cc1c8701d62c90780b157111e3403a012937b2fb; bridge 07f91eb4bdb211b00ddaaffd9a62ecaebb31c222f2ca660f94fdc0991a50cee0; planner 565ecfe08716664f25efbbb0bf9e1f78154cf951fcdf4212db6335298b8c074c. C99/WASM not separately rerun; resource sampler only. Public core untouched, no billing/Render changes. Further work: stable per-task output allowances, wave-level adaptation, larger bounded workloads and multi-host validation.
