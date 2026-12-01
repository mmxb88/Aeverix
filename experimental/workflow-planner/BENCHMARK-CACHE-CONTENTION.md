# Compilation cache: separate hit and miss locking

Baseline: b94bff3e202beb723acdfae5ee973d80c5c9336e. Existing source-only core.Cache uses one mutex for LRU metadata and compilation. Candidate separates the miss compilation gate from metadata locking. Hits and Stats can proceed while a miss compiles; queued misses recheck the cache. At most one compilation per cache; no negative caching. Entry, source and instruction limits unchanged. Existing explicit host authorization requirements unchanged. This is NOT a cross-request cache of BoundProgram, an MCP integration, a hard RAM bound or a new capability.

## Executed validation

Linux amd64, Go 1.23.2, Intel Xeon Platinum 8573C, GOMAXPROCS=4. Local recovered public 0.0.29 core with the exact experimental resource reader and the exact baseline cache.go blob 730bd5d5d9d13534ec274db7c4a368cf68589131. The complete experimental nativecore was not reconstructed. Three new tests plus existing regression suite: 240 passing test/subtest events, 77 top-level, race detector and vet passed. Deterministic blocked-compiler test verifies warm lookup and Stats can finish before compilation; 64 concurrent same-key requests yield one compilation; failed misses preserve warm state. Prior targeted bridge suite also passed, but full experimental nativecore/bridge/MCP validation still pending.

Test JSONL SHA-256: 5715e9b5b21e811cda639d2ae985b5cb1510107c1b52aa894bf68d39c9d48971.

## Before/after benchmark

Identical benchmark body, same local engine, only cache.go changed. Five alternating rounds. Every iteration performs 64 warm lookups and one unique 201-statement compilation in a concurrent goroutine. Report elapsed lookup batch divided by 64 separately from full iteration. Timing overlap depends on scheduling. Each cell: full ns/op / warm ns/lookup / B/op / allocs/op.

| Round | Baseline | Candidate |
|---|---|---|
| 1 | 373193 / 4169 / 320949 / 2250 | 345109 / 57.18 / 320921 / 2250 |
| 2 | 455082 / 5167 / 320963 / 2250 | 372511 / 50.66 / 320908 / 2250 |
| 3 | 356055 / 3876 / 320918 / 2250 | 348998 / 50.72 / 320948 / 2250 |
| 4 | 380697 / 4129 / 320937 / 2250 | 356188 / 75.22 / 320943 / 2250 |
| 5 | 358874 / 3959 / 320916 / 2250 | 423057 / 60.49 / 320981 / 2250 |
| Median | 373193 / 4129 / 320937 / 2250 | 356188 / 57.18 / 320943 / 2250 |

Warm lookup median -98.62% under this workload only. Whole-batch timing overlaps; no reliable end-to-end speedup or allocated-memory reduction established. No peak RSS, cloud, token or cost claim.

Benchmark log SHA-256: e1b7cfb4abfe3ed732654ac944e52ee09ff6fe6c0d4dcfaf2c88c7a7d3f867d4.

Reproduce in nativecore with offline Go (full experimental sources may produce different measurements): go test -race -count=1 -json ./...; go vet ./...; go test -c -o /tmp/cache-candidate. In a separate identical checkout replace cache.go with the baseline blob and keep only the benchmark function and its fmt/strings/testing/time imports from cache_dispatch_test.go, then go test -c -o /tmp/cache-baseline. Alternate the binaries with GOMAXPROCS=4 and -test.run '^$' -test.bench '^BenchmarkCacheWarmConcurrentMiss$' -test.benchmem -test.benchtime=150ms for five rounds.

No public or Professional release, Stripe/Render changes or new expense. Next: full experimental regression and a separate bounded authorized schema-keyed prepared-program cache, not a reuse of the source-only cache for bound programs.
