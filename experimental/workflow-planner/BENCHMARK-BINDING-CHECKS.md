# Bounded binding validation without temporary sets

Baseline bbec5f8d5e00bbd63a3cb64bc27a621d004f7a81. Last full Linux validation 7cdae59dc8c160820de676ceeffbb5daf01eabd6. Replace the two temporary name/dependency sets per task in ExecuteTyped and ExecuteRecords with bounded scans of the existing private copies (maximum 16 bindings and 16 dependencies). Keep name, direct dependency, duplicate, source task and record field checks. Graph validation remains in workflow.Execute; no change to permissions, outputs, dispatch or caller ownership. The scans are quadratic in the bounded number of names, not a general unbounded replacement for hash tables.

## Isolated validation

Linux amd64, AMD EPYC 9V74, Go 1.23.2, GOMAXPROCS=2. Temporary dependency-free module used the exact new helper and test files, previous record schema helper, and reconstructed repository types and bindingName/fieldName/typedType. No actual VM, complete bridge or MCP execution. TestBindingChecksParity passed with race detection: 10,049 fixtures comparing old and new decisions for both modes (20,098 comparisons). Go vet passed. Both valid and invalid fixtures include missing tasks/fields, duplicate names, invalid names and undeclared dependencies.

Three 60ms benchmark samples per variant, grouped order, 48 samples total. Fixture preparation excluded. Median latency and median reported heap allocations:

| Mode | Bindings | Before ns/op | After ns/op | Before B/op | After B/op | Before allocs/op | After allocs/op |
|---|---:|---:|---:|---:|---:|---:|---:|
|typed|0|19.26|5.283|0|0|0|0|
|typed|1|54.96|18.15|0|0|0|0|
|typed|4|253.0|121.3|0|0|0|0|
|typed|16|3053|817.4|2014|0|4|0|
|record|0|18.85|5.096|0|0|0|0|
|record|1|66.44|23.30|0|0|0|0|
|record|4|257.0|125.3|0|0|0|0|
|record|16|2834|867.8|2014|0|4|0|

For typed 16 bindings baseline bytes varied 2013–2016 B/op, with four allocations. All other allocation figures were stable. These are local validation microbenchmarks, not whole workflow speedups or physical memory savings; no statistical significance claim. Tests and benchmark logs SHA-256 c83f6c6946d26b2f96a8f148574512095d54fb35f0325e40f1e79549f9d14bf8 and 9d7a320f01de9e93546fde6ee25ff87f18f1d0a421c0cbb1d8c056ea5213c421. Exact tested Git blobs 290549d6a060c2695d9b4a4cf14efec04f12f064 and 22f71b4220e3d6ce28ae94e4762111338c26a7d1.

Reproduce in corebridge:
```sh
GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -race -count=1 -v -run '^TestBindingChecksParity$'
go vet ./...
GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkBindingChecks$' -benchmem -benchtime=60ms -count=3
```

Full integrated compilation and original validator remain pending; local github.com DNS resolution unavailable. Run full validator and paired process benchmark against the last validated SHA, including a 16-binding workload. No commercial or release changes.
