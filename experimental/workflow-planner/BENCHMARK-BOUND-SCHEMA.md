# Bounded typed schema key construction

Baseline 584fbeb49d03a39661b3b40777d7273b790fc21e. Replace growing strings.Builder with a local 1152-byte scratch buffer, canonical sorted schema encoding unchanged. Compare the MRU key directly, then use the exact composite map key. Go 1.23.2 optimizes the transient byte-to-string comparisons/lookups in this workload; no unsafe conversions or hash-only keys. Allocate an owned schema string only on insertion after retention limits are checked. Source, schema and policy all participate in matching. The stack buffer size assumes the current maximum of 16 names of 64 bytes, six-byte types and two delimiters. Revisit when extending native types. No API, policy, capacity or accounting changes.

## Isolated cache evidence

Identical stub compiler/types from [previous experiment](BENCHMARK-BOUND-CACHE-NODES.md), not native compilation or execution. Local Go 1.23.2 linux/amd64, AMD EPYC 9V74, GOMAXPROCS=2. Baseline exact cache blob 8076496c36b8f56dc998528c0cbcdc9640d49126; candidate e59b379f9054e03866bddefc6cebfe03b2ddc46c. Both use exact capacity blob 7443a51022eaff9fb884f10d17652ec30bdd602c. Four synthetic tests on each revision (eviction, concurrent capacity, schema/policy separation, maximum schema); race detector and vet passed. The new benchmark warms all entries before timing and uses 64-byte input names of type string. Five sequential before/after pairs, 100ms per subbenchmark; 60 measurements. Stub compilation is outside timed loops.

| Fields | Access | Before B/op | After B/op | Before allocs/op | After allocs/op | Before median ns/op | After median ns/op |
|---:|---|---:|---:|---:|---:|---:|---:|
|1|same|192|0|2|0|248.5|143.8|
|1|alternate|192|0|2|0|236.6|168.0|
|4|same|960|0|4|0|734.0|347.1|
|4|alternate|960|0|4|0|684.6|408.1|
|16|same|3264|0|6|0|2499|1493|
|16|alternate|3264|0|6|0|2446|1593|

Raw latency samples in ns/op (before -> after):
- 1 same: 220.2,260.2,255.4,223.3,248.5 -> 131.2,147.9,148.3,139.4,143.8
- 1 alternate: 236.6,227.6,226.7,260.1,259.9 -> 166.4,176.7,168.0,162.5,175.3
- 4 same: 634.9,842.7,779.7,734.0,650.2 -> 339.7,352.7,326.7,409.6,347.1
- 4 alternate: 659.8,729.7,869.3,684.6,652.8 -> 402.4,431.8,377.0,464.5,408.1
- 16 same: 2370,2499,3466,2853,2458 -> 1477,1493,1380,1686,1607
- 16 alternate: 2446,2419,2892,2547,2319 -> 1523,1593,1543,1731,1644

Every measured subbenchmark reported the same allocation counts per revision shown above. No statistical significance test. Raw benchmark log SHA-256 92144b2b3c36648e083eefa4211b09fe94102bbb0d11e92dbd6d1c3fea81d0ee. No RSS, cloud cost, token or native execution gain claimed.

## Reproduction and outstanding validation

For the isolated benchmark, use the stub from the preceding report with exact cache files from each revision, and copy the same nativecore/bound_cache_schema_test.go into both temporary Go 1.23 modules. Build with GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -c -o cache.test, then alternate binaries five times with GOMAXPROCS=2 and -test.run '^$' -test.bench '^BenchmarkBoundCacheSchemaHits$' -test.benchmem -test.benchtime=100ms. The new maximum-schema test can also run in these isolated modules. The remaining three synthetic tests were inherited from the preceding local cache exercise.

For native validation, repeat the benchmark on the two exact full experimental trees using the same test file, run go test -race -count=1 ./... and go vet ./..., then the existing exact-commit validator and paired process RSS/CPU harness. Full checkout remains unavailable in the terminal (github.com DNS resolution failed). Native/MCP and physical peak RAM validation are still pending. Do not merge or release on the basis of this experiment.
