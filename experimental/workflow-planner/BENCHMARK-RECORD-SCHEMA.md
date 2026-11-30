# Record schema metadata reuse

Baseline 028ef9e839fe68145dc6f14020cbb01c1c25ccdf; last full Linux validation 7cdae59dc8c160820de676ceeffbb5daf01eabd6. Independent profiling showed ExecuteRecords accounting for 35.62% of flat allocated bytes in the measured record workflow. This is not attribution of that entire share to schema metadata.

ExecuteRecords already owns a private copied field declaration, bounded to 16 fields. Remove the redundant outer schema map and each task's additional field-type map. Check names, types and duplicates in the existing slice, and resolve exact field names in the same declaration during dependency preflight and preparation. Missing task or missing field still yields the empty type and is rejected. No caller-owned storage retained beyond the prior behavior, no change to emit order, native permissions, caching, dependency validation or wire format. Typed workflows are unchanged in this step. Worst-case linear lookup over 16 fields and quadratic duplicate validation are deliberate bounded trade-offs; heavy repeated lookups may favor the old map and should be measured end-to-end.

## Local isolated validation

Go 1.23.2, Linux amd64, AMD EPYC 9V74, GOMAXPROCS=2. A temporary dependency-free module used the exact new helper and test files, with reconstructed Field, fieldName, typedType and MaxRecordFields from the repository. TestRecordSchemaParity passed under race detection: 10,034 declaration cases (18 field counts, 16 duplicate cases, 10,000 seeded randomized cases); additionally checks exact lookup on accepted declarations. Go vet completed successfully. No VM, planner or complete bridge execution.

Benchmark includes validating one already copied declaration and performing either 1 or 16 successful queries. Baseline creates a map kept live via a package sink to model retention; the new method scans the existing slice. Three 70ms samples per variant per scenario (36 samples), grouped order, not alternating. Median latency:

| Fields | Queries | Old B/op | New B/op | Old allocs/op | New allocs/op | Old ns/op | New ns/op |
|---:|---:|---:|---:|---:|---:|---:|---:|
|1|1|336|0|2|0|122.5|14.01|
|1|16|336|0|2|0|175.9|52.95|
|4|1|336|0|2|0|195.0|56.23|
|4|16|336|0|2|0|371.6|195.8|
|16|1|1208|0|2|0|871.3|358.9|
|16|16|1208|0|2|0|1195|657.0|

These are schema preparation plus lookup costs, not standalone cached lookup latency. No general latency, RSS, cloud cost or CPU claim. All 36 allocation measurements were consistent. Raw latency samples (old then new):
- 1/1: 122.5,164.9,118.9 / 14.86,14.01,13.92
- 1/16: 226.1,174.9,175.9 / 55.70,52.71,52.95
- 4/1: 195.0,189.5,200.5 / 56.23,54.08,58.88
- 4/16: 352.0,371.6,383.7 / 203.8,188.7,195.8
- 16/1: 871.3,869.0,886.2 / 343.3,358.9,358.9
- 16/16: 1236,1193,1195 / 651.2,657.0,674.1

Tested Git blobs c779a280c4f0b22e085a0ad7a06f22fa95d64179 and b504f97b0f9466ccc3129f400213c5974f3c0afe.

Reproduce from corebridge:
```sh
GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -race -count=1 -v -run '^TestRecordSchemaParity$'
go vet ./...
GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkRecordSchema$' -benchmem -benchtime=70ms -count=3
```

Run the original full validator and existing record tests next. Compare full bridge and process workloads with many consumers of one producer as well as typical small workflows. The integrated change has not been compiled or executed in the full checkout here; the terminal cannot resolve github.com. The Dot's reconstructed checkout is the available route to independent full validation. No commercial or release changes.
