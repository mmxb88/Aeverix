# Bounded typed-program cache (experimental)

Baseline: a0f17eaf9919279808e44ee0b98546a2b06bd70b. Opt-in host-owned LRU for immutable BoundProgram objects. Exact source, sorted validated input schema and host Permissions are in the key; no runtime inputs, outputs or runtime limits retained. Retained keys and bytecode counts use existing 16-entry, 128 KiB key and 32768-instruction caps; these are not total heap or RSS limits. One compilation at a time per cache, hits can proceed during compilation, errors are not cached. Clone retained source and schema strings. Host must supply current permissions, isolate trust domains, and not mutate schema concurrently. Existing prepared handles remain host-authorized handles; cache eviction does not revoke them. No automatic integration with MCP.

## Local validation scope

Linux amd64, Go 1.23.2, Intel Xeon Platinum 8573C, GOMAXPROCS=4, offline. Partial reconstructed 0.0.29 core, prior cache/resource fixes, exact experimental check.go blob 9f8887a1a13a97fecd2dec9a5d62838a9513333c, locally reconstructed typed-input implementation (not byte-identical to experimental native_inputs.go). The full branch was NOT recovered or validated. Three new tests passed; 243 total test/subtest pass events, zero failures, race detector and vet passed. New source blobs verified against local tested files before branch update. Full nativecore and MCP validation remains required.

Test JSONL SHA-256: 9805e41e13a6325f6c54418ff69bcf0ef78195063242365811b58a409b8cede1

## Repeated short typed program, five alternating rounds

Both modes prepare or retrieve and then execute emit input_x * 7; with input_x=6 and fuel 100. Every result checked as 42. Cached mode prewarms before timing. Cells are ns/op / B/op / allocs/op.

| Round | Fresh | Cached |
|---|---|---|
| 1 | 10150 / 7153 / 67 | 1509 / 816 / 11 |
| 2 | 11795 / 7153 / 67 | 1292 / 816 / 11 |
| 3 | 11666 / 7154 / 67 | 1284 / 816 / 11 |
| 4 | 8751 / 7153 / 67 | 1354 / 816 / 11 |
| 5 | 8059 / 7153 / 67 | 1274 / 816 / 11 |
| Median | 10150 / 7153 / 67 | 1292 / 816 / 11 |

Median reductions: 87.27% elapsed time, 88.59% allocated bytes, 83.58% allocation count. This is a warm-hit microbenchmark, not overall workflow throughput, peak RAM, token use or cloud cost evidence. Cache retention and miss-heavy workloads need separate measurement.

Benchmark log SHA-256: 75e3c4bcf7ae85593bfc0bf4f9ca92f6e5e0fe3c687347c6dfacb681c8128d42

Reproduce from experimental/workflow-planner/nativecore (complete checkout may differ):
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=4
go test -race -count=1 -json ./...
go vet ./...
go test -c -o /tmp/aevrix-bound-bench
for i in 1 2 3 4 5; do
  if [ $((i % 2)) = 1 ]; then modes='fresh cached'; else modes='cached fresh'; fi
  for m in $modes; do
    /tmp/aevrix-bound-bench -test.run '^$' -test.bench "^BenchmarkBoundCache$/$m$" -test.benchmem -test.benchtime=100ms
  done
done
```

No public release, commercial integration, billing or infrastructure changes.
