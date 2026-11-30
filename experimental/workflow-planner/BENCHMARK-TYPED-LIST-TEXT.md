# Typed integer list text assembly

Baseline 16906d3eb881c933fe76a13bd32cc8cabbbc861d. Last fully validated Linux checkpoint: 7cdae59dc8c160820de676ceeffbb5daf01eabd6. Replace the intermediate strings.Join allocation in typedText's integer list branch with one exactly sized output buffer, with direct empty and one-element cases. Both typed flow and single-field record flow use this formatter. Existing nil-payload check, trusted collector assumption (at most 256 canonical decimal int64 elements), exact text format and all surrounding validation/budgets remain unchanged. Multi-field record formatting remains unchanged. The helper is private, not an unbounded public string formatter.

## Local isolated evidence

Go 1.23.2, Linux amd64, AMD EPYC 9V74, GOMAXPROCS=2. Exact two new dependency-free Go files tested in a temporary module. 1,260 comparisons with old formatting passed with race detection (nil, empty, extremes, all sizes 0..256 and 1000 seeded random lists); go vet passed. Five 80ms samples per variant per scenario, grouped rather than alternating, 50 samples. Benchmark lists use 16-digit decimal strings and verify output equality each iteration. Median:

| Elements | Before ns/op | After ns/op | Before B/op | After B/op | Before allocs/op | After allocs/op |
|---:|---:|---:|---:|---:|---:|---:|
|0|27.95|3.963|3|0|1|0|
|1|38.25|38.91|24|24|1|1|
|4|98.85|52.74|160|80|2|1|
|16|249.2|149.8|608|320|2|1|
|256|2932|1875|9728|4864|2|1|

One-element median slightly slower with overlapping samples; no general significance claim. No VM execution, real workflow throughput, RSS or cloud cost claim. Raw log SHA-256: tests 38dac184e684c09845af623c1fbe65e9550a3f7ba80904669662d077af5c2f5d; benchmark de7ddc7c1fb40ffec7a7d2e42fd94fb61be78b57d110b90fdc63844f5a22e82e. Exact source and test blobs a626933f9eb45423426eba75065d313b775357c4 and 014eb838f628ae2e0ccc4fccd68dbbf4aea5adc6.

Reproduce in corebridge or a fresh Go 1.23 module containing these two files:

```sh
GOMAXPROCS=2 GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go test -race -count=1 -v -run '^TestTypedIntsTextParity$'
go vet ./...
GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkTypedIntsText$' -benchmem -benchtime=80ms -count=5
```

Full integrated bridge validation pending: local terminal github.com DNS resolution failed. Next run the original validator and existing typedflow/recordflow and record text parity tests; compare real list-heavy MCP workloads as well as the usual warm workload. No commercial or publication changes.
