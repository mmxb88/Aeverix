# Inline wave task execution

Baseline c252aca8b415322ff2a39ba2521e22718729ea72. Typed and record backends use the caller goroutine for one admitted task, spawning at most n-1 additional goroutines; single-task batches execute synchronously. This is not a persistent worker pool. All tasks are joined before returning. Existing dependency barriers, input/output validation, permission checks and fuel remain unchanged. No modification of the plain or legacy dataflow backend.

## Validation

Linux amd64, Intel Xeon Platinum 8573C, Go 1.23.2, GOMAXPROCS=4. Reused the partial local reconstruction from BENCHMARK-WORKFLOW-BOUND-CACHE.md, including exact native_inputs.go, bound_cache.go, check.go and baseline typedflow.go/records.go blobs. Not the complete nativecore/bridge/MCP checkout. Twelve targeted bridge tests and one MCP test passed under race detector; go vet and MCP build passed. New deterministic barrier test covers widths 1 through 4, every task exactly once and join before return. Existing tests cover permission/limits/cancellation and concurrent workflows. New candidate subprocess smoke passed 5000 calls with/without cache and four permission denials. Full regression pending.

Race log SHA256 dc4c1ac4f3903ecbbcb2df497852aef8be6a648af072789e528154577cfc7548
MCP smoke SHA256 6db753094005f2ba8741cde4bca66d5cfeda7badea827d29e32415ac33eaa002

## Benchmark

Eight independent short tasks (emit 6 * 7;), prewarmed bound cache, 1 or 4 workers. Every run checks eight result entries and final value. Same benchmark body, five alternating before/after rounds; timings vary with host contention. Each cell is ns/op / B/op / allocs/op.

| Round | Typed 1 before | Typed 1 after | Record 1 before | Record 1 after |
|---|---|---|---|---|
| 1 | 80451 / 9723 / 152 | 17214 / 8954 / 136 | 99956 / 17820 / 202 | 22582 / 17051 / 186 |
| 2 | 83983 / 9722 / 152 | 14904 / 8953 / 136 | 86923 / 17820 / 202 | 23033 / 17052 / 186 |
| 3 | 162196 / 9724 / 152 | 53284 / 8954 / 136 | 168058 / 17818 / 202 | 57571 / 17051 / 186 |
| 4 | 85348 / 9723 / 152 | 44227 / 8953 / 136 | 124553 / 17821 / 202 | 53631 / 17051 / 186 |
| 5 | 115145 / 9724 / 152 | 23921 / 8954 / 136 | 138560 / 17821 / 202 | 34290 / 17051 / 186 |
| Median | 85348 / 9723 / 152 | 23921 / 8954 / 136 | 124553 / 17820 / 202 | 34290 / 17051 / 186 |

| Round | Typed 4 before | Typed 4 after | Record 4 before | Record 4 after |
|---|---|---|---|---|
| 1 | 81588 / 9234 / 114 | 74064 / 7925 / 112 | 89763 / 17376 / 164 | 75245 / 16062 / 162 |
| 2 | 98855 / 9233 / 114 | 79039 / 7928 / 112 | 96025 / 17377 / 164 | 77700 / 16059 / 162 |
| 3 | 147668 / 9225 / 114 | 84105 / 7905 / 112 | 127252 / 17372 / 164 | 161392 / 16062 / 162 |
| 4 | 67960 / 9220 / 114 | 114871 / 7906 / 112 | 120159 / 17371 / 164 | 90500 / 16060 / 162 |
| 5 | 95054 / 9220 / 114 | 83733 / 7916 / 112 | 88052 / 17371 / 164 | 61404 / 16061 / 162 |
| Median | 95054 / 9225 / 114 | 83733 / 7916 / 112 | 96025 / 17372 / 164 | 77700 / 16061 / 162 |

Single-worker median elapsed reduction 72.0% typed, 72.5% record on this workload. Four-worker timing ranges overlap, no robust latency gain established. Allocation counts decline in all four cases. Benchmark log SHA256 86927c813d1e09bccddab0016adf1b4f1852f125b80e0650f5e32d09ac80154b.

## Physical memory observation

GNU /usr/bin/time maximum resident set size, KiB, on the actual local MCP process only. Five alternating pairs with 1000 requests each (500 typed and 500 record), one worker, fuel 200, output 100, emit granted, bound cache on. Both binaries built from identical partial source except inline change. Pair stdout compared byte-for-byte: identical for all five pairs.

| Round | Before KiB | After KiB | Before seconds | After seconds |
|---|---:|---:|---:|---:|
| 1 | 8628 | 8440 | 0.18 | 0.13 |
| 2 | 8800 | 9384 | 0.18 | 0.13 |
| 3 | 8924 | 9008 | 0.18 | 0.13 |
| 4 | 8528 | 9160 | 0.22 | 0.13 |
| 5 | 9100 | 8860 | 0.19 | 0.13 |
| Median | 8800 | 9008 | 0.18 | 0.13 |

RSS ranges overlap and median increases; no physical memory reduction established. Elapsed timer has 0.01 s resolution. No cloud or token or cost claim. RSS log SHA256 e59ff3537a6cc0c07c896264dd14202c1303c0a4cb891b4097d711e59e2ba482.

## Reproduction

Use identical baseline and candidate checkouts, copy inline_wave_bench_test.go into baseline bridge, build both with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=4, go test -c and go build ./cmd/aevrix-workflow-mcp. Alternate benchmark binaries with -test.run '^$' -test.bench '^BenchmarkInlineWave$' -test.benchmem -test.benchtime=100ms for five rounds. Generate identical input using the existing smoke helper:

```python
import mcp_bound_cache_smoke as s, json
rows = [s.request(1, 'initialize', {'protocolVersion':'2025-11-25'}), s.request(None,'notifications/initialized')]
for i in range(1000):
    t = ('aevrix_typedflow', 'aevrix_recordflow')[i % 2]
    rows.append(s.request(i+2, 'tools/call', {'name':t, 'arguments':{'tasks':s.tasks(t)}}))
open('/tmp/inline-rss-input','w').write(''.join(json.dumps(r)+'\n' for r in rows))
```

Input SHA256 9df46bc5e14f0542c48b7be3e78711fdcdd6b71fb66081ea5a828cd3eace30fd. Alternate binaries under /usr/bin/time -f '%M %e' with --workers=1 --fuel=200 --output-bytes=100 --allow-emit --bound-cache, redirect identical input and compare output. Full checkout may yield different measurements.

No release, commercial, billing or infrastructure changes.
