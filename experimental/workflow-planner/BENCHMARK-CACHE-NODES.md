# Ordinary compilation cache metadata reuse

Baseline da4ebd17c3edd801b53051d7db30d881e5e5c6f8. Replace container/list metadata plus boxed values with intrusive cache-owned nodes. Reuse the last evicted node without reusing or mutating any returned compiled Program. Preserve key ownership, LRU semantics, source/instruction/entry ceilings, per-cache miss serialization, independent warm lookup and execution limits. BoundCache is unchanged.

## Local evidence

Go 1.23.2 linux/amd64, AMD EPYC 9V74, GOMAXPROCS=2, offline toolchain. A common reconstructed 0.0.29 module with the experimental resource sampler files and exact baseline cache.go a670cec178e8745b575493f8bd3ab3fbfda43546 was used. Only cache.go differs between benchmark trees, both include the same new test file. This is not the complete experimental branch and does not include all experimental compiler, bridge, or MCP changes. Both versions pass the LRU handle regression and available targeted cache tests; candidate reconstructed suite passed 238 test/subtest events and four tested packages, three packages without tests, race detector and go vet successful. No new physical RSS measurement.

Five alternating pairs, 200ms per benchmark. Seventeen sources cycle through a sixteen-entry cache, forcing steady eviction. Metadata benchmark uses a fixed prepared Program to isolate cache overhead; real compilation benchmark compiles the distinct sources on every miss.

| Round | Metadata before ns/op | After ns/op | Compile before ns/op | After ns/op |
|---|---:|---:|---:|---:|
|1|145.9|82.02|1740|1578|
|2|141.0|80.74|1678|1502|
|3|139.4|78.12|1643|1606|
|4|149.7|81.19|1609|1650|
|5|142.9|79.90|1759|1557|
|Median|142.9|80.74|1678|1578|

Metadata: 88 to 8 B/op (-90.91%), 3 to 1 allocs/op (-66.67%), median latency -43.50%. Real compilation: 2867 to 2787 B/op (-2.79%), 25 to 23 allocs/op (-8%), median latency -5.96%; timing ranges overlap. These reductions concern allocations, not retained heap or peak RSS, and are workload-specific. No statistical significance test. No cloud savings or full engine validation.

Reproduce on both matching trees using GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOMAXPROCS=2: go test -race -count=1 -json ./...; go vet ./...; go test -c -o core.test .; alternate executables with -test.run '^$' -test.bench '^BenchmarkCacheEviction(Metadata|Compile)$' -test.benchmem -test.benchtime=200ms.

Test log SHA-256 4d80ff9819d3e7481f58a361c4bad81dc8540875b88377972674a8e13fac9cab. Benchmark log SHA-256 2f8cfb334ed6b83364daf9da0b9fe3277f3bc8a28f9775bc51eb262410bdda3c.
