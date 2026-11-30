# Canonical native integer decoding

Baseline 26cba7fd8d85a10bf13969c49798118505b267fe, native_inputs.go blob f7530a01de7bdc700e2a1d79fe78ad6286004b8b. Replace FormatInt with AppendInt into a bounded local 20-byte array after successful ParseInt. This preserves the complete signed decimal int64 range, rejection of noncanonical spellings, and even the numeric return on a failed parse. No unsafe conversion, no change to input fuel, list or byte budgets, authorization or VM semantics. Both scalar and list input decoding use boundInt.

## Isolated evidence (actual helper, not full engine)

The baseline and candidate functions were extracted into a temporary Go module with only strconv; the baseline body was checked against the exact GitHub source. No stub compiler or VM was needed. Go 1.23.2 linux/amd64, AMD EPYC 9V74, GOMAXPROCS=2, offline. TestBoundIntParity checks both returned values on 18 explicit edge cases and 400000 deterministic generated cases (100000 random signed int64 decimals, each plus prefixed variants and random byte strings). Race-enabled test and go vet passed.

BenchmarkBoundInt uses eight valid decimal strings, including both int64 endpoints, small and large values. Five baseline samples followed by five candidate samples (not alternating), 150ms each:

| Run | Baseline ns/op | Candidate ns/op | Baseline B/op | Candidate B/op |
|---|---:|---:|---:|---:|
|1|45.24|35.94|12|0|
|2|46.42|35.66|12|0|
|3|46.46|36.25|11|0|
|4|50.19|36.82|11|0|
|5|46.15|34.33|12|0|
|Median|46.42|35.94|12|0|

Median latency -22.58%; displayed allocated bytes 12 to 0. Both display 0 allocs/op because the benchmark reports integer averages and some small integers already avoid allocation. This is not evidence of a reduction in displayed allocation count. Timing is workload-specific; no significance test and no physical RSS or full VM claim. Raw benchmark log SHA-256 ac3d75bf45a753116ddec6c3c6d2a0c0fa173a891c36da2b78c59bc3d3ab5f6e.

## Reproduce

For isolated reproduction, place only the new boundInt function and import strconv in a temporary module, alongside native_inputs_int_test.go (which contains the baseline). Run GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -race -count=1 -v; go vet ./...; go test -run '^$' -bench '^BenchmarkBoundInt$' -benchmem -benchtime=150ms -count=5. The same test and benchmark can run within the nativecore module once a complete clone is available. Full native/MCP regression and paired process RSS benchmark remain pending: terminal DNS resolution for github.com failed. No commercial or public release changes.
