# Working-set diagnostic (pending local validation)

Reference engine: `d95a176ebcac48b93fe50670ab1bff8290a5fe00`. This commit adds only a Go test/benchmark and this note; no change to cache behavior, production binaries, defaults, permissions, Professional, or the original benchmark.

The synthetic sequence comprises 96 requests, one rotating source (12 variants) plus 1, 7 or 15 fixed sources. At capacity 16 the independent LRU predictions are 13/103/111 misses and 0/87/95 evictions. The test examines the actual cache membership and returned handle before/after each serial Get. For these valid inputs, a miss on this uncontended path entails successful preparation; it is not a direct compiler instrumentation counter. Evictions are derived from actual occupancy changes after a confirmed insertion. Capacity zero means no retention, not bypassing the cache object. Timing is a separate uninstrumented benchmark of the same synthetic sequence. Each operation is a fresh cache and an entire 96-request batch, not an MCP request. No VM execution, worker scheduling, JSON, or RSS is measured by this test.

## Authorized Debian WSL2 handoff

Use the existing local approval, isolation and locking process. No hosted runners or network dependencies. Verify the exact new SHA and clean tree; record Go version, cgroup limits and hashes. On the approved checkout:

```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestBoundCacheWorkingSetDiagnostic$' .
go test -run '^$' -bench '^BenchmarkBoundCacheWorkingSetDiagnostic$' -benchmem -benchtime=200ms -count=5 .
go vet ./...
```

Preserve raw output, exit status and SHA-256. Benchmark times and allocations are per batch. The full original 21-step validator should still run on the approved new SHA; no claim of validation until local evidence arrives.

## Follow-up on the original MCP workload

Reuse the existing WSL2 workload and validated binaries (A, B and candidate as needed); do not substitute this synthetic corpus for the original. First measure the candidate using fixed workers 1/2/4 and fixed cache entries 0/4/8/16 with --bound-cache enabled, adaptive workers/cache/dispatch disabled, 2/8/16 tasks, identical inputs/results, alternating or balanced order and unchanged CPU/RAM limits. Include a separate true bypass control without --bound-cache. Distinguish cold process from warmed cache. Record wall time, CPU, per-process RSS and cgroup peak separately; keep raw timings, request/response hashes and per-pair differences. Profile only reproducible regressions; use a distinct temporary diagnostic build if actual MCP compiler-entry/eviction counters are required, and keep its timings separate from uninstrumented comparisons. Do not infer a production performance gain from this test.

Status: authored from the verified cache source; no local execution yet, no performance claim. Do not merge PR #25.
