# Record result text assembly

Baseline 7cdae59dc8c160820de676ceeffbb5daf01eabd6, validated on Linux. Independent profiling attributed 19.39% of flat record-workflow allocated bytes to RunWave.func1 in the instrumented workload; this does not establish how much of that share comes from text assembly. See [independent profiling report](https://github.com/mmxb88/Aeverix/blob/5dc3ead9b892180048119635c2c666da439e5556/experimental/workflow-planner/validation-evidence/7cdae59/README.md).

Avoid allocating an intermediate string for each output field, and avoid repeatedly expanding a builder. A single field reuses typedText; multiple fields first verify exact type and remaining byte budget, then allocate one sized builder. The trusted collector's formatting semantics are unchanged, including list delimiters, UTF-8 validation, decimal int64 strings and newline accounting. Allocate the record map only after successful formatting. Existing wave synchronization, permissions, validation and publication gates unchanged.

## Isolated component evidence

Go 1.23.2 Linux amd64, AMD EPYC 9V74, GOMAXPROCS=2, offline. Tested the exact new helper and test in a two-module temporary reconstruction with the core.Value struct and Field type from the source, and the previous typedText implementation. No VM, workflow executor or MCP transport involved. TestRecordTextParity passed with race detection (10,103 comparisons: 17 field counts with six boundary budgets, 10,000 seeded mixed valid/invalid inputs, one cardinality mismatch); go vet passed. Five samples per variant for each of three field counts, 100ms; same binary, grouped order, not alternating. The baseline reproduces the old text loop only, excluding the map. Fixture uses a large signed integer, UTF-8 text, integer list and bool.

| Fields | Before B/op | After B/op | Before allocs/op | After allocs/op | Before median ns/op | After median ns/op |
|---:|---:|---:|---:|---:|---:|---:|
|1|48|24|2|1|57.50|35.44|
|4|264|80|7|1|272.1|110.7|
|16|1128|288|21|1|1058|365.0|

Raw ns/op samples (before -> after):
- 1: 56.70,62.06,58.47,57.50,57.45 -> 38.25,36.58,35.44,35.05,35.03.
- 4: 265.5,272.1,318.8,356.0,266.6 -> 105.0,108.5,113.5,110.7,134.1.
- 16: 1005,1150,1082,1058,996.1 -> 362.2,364.3,497.3,401.3,365.0.

Allocation metrics identical within each group. Benchmark log SHA-256 3b846298e5118b20ed4492f0d05794855057852026d5fa5451542c15c76b8da0. Tested source blobs b2f7edf350b3b279bc9c2502e37faf24f24894e3 and 852887773cbf30e474840540eea53480eba95c92. No statistical significance or whole-process gain claimed.

## Reproduce and validate

In complete corebridge module run GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -race -count=1 -run '^TestRecordTextParity$'; go vet ./...; go test -run '^$' -bench '^BenchmarkRecordText$' -benchmem -benchtime=100ms -count=5. The old baseline formatter is contained in the test. Then run full original validator and existing BenchmarkWorkflowBoundCache/record_cached with alternating matched binaries; repeat benchmark_process.py for real process RSS/CPU and verify output parity. Use a multi-field record workload too. The RunWave integration itself has not been compiled or tested in the complete checkout; terminal github.com DNS resolution fails. No release, commercial or Stripe/Render change.
