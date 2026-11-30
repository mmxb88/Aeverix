# Opt-in workflow bound-program cache

Baseline: af461afb394ce0ea6e69f9731c8149e1d4a7c13d. A host-owned core.BoundCache is now available to ExecuteTyped and ExecuteRecords through WithBoundWorkflowCache. MCP supports --bound-cache (default false), creating a cache for one local trusted session. Programs only, never runtime values, results or execution limits. Existing core entry/key/instruction bounds apply, not physical RAM. Use distinct caches for distinct trust domains. No new tool arguments, privileges, public or Professional release. Policy still checked per workflow, including warm entries.

## Validation scope

Linux amd64 Go 1.23.2, GOMAXPROCS=4, offline. Reconstructed public 0.0.29 core with experimental cache and exact native_inputs.go blob f7530a01de7bdc700e2a1d79fe78ad6286004b8b; other experimental nativecore changes and full existing regression suites are not all present. Exact baseline typedflow.go, records.go, dataflow.go, planner and MCP production sources recovered by Git blob verification. 243 core pass events, 11 targeted bridge tests and 1 new MCP session test passed with race detector and vet. Three new bridge tests cover parity, changing inputs, cross-tool reuse, denied emit, output/fuel limits, cancellation, 64 concurrent typed and 64 record workflows, and nil opt-out. MCP unit test checks parity, permission denial after warming, and rejects caller-supplied cache setting. Full branch regression still required.

Core JSONL SHA-256 fad5fb8ff064814ba7350dee5f81452088dba79c210ad8fff0b2af60386028e8
Bridge and MCP race log SHA-256 8e691154c3a30a0c354647c59c1f48917dcdd6a599f28b8b6a2d46aa067c74be

## Warm repeated two-task Go workflow benchmark

Five alternating trials per configuration; source emits 6, sink binds and emits 42. Cache prewarmed; each result checked. Raw samples: ns/op / B/op / allocs/op.

| Round | Typed fresh | Typed cached | Record fresh | Record cached |
|---|---|---|---|---|
| 1 | 65004 / 17195 / 155 | 30412 / 5673 / 57 | 45465 / 19213 / 169 | 37640 / 7683 / 71 |
| 2 | 53726 / 17196 / 155 | 30272 / 5673 / 57 | 63999 / 19212 / 169 | 48928 / 7681 / 71 |
| 3 | 45693 / 17196 / 155 | 37280 / 5673 / 57 | 70097 / 19214 / 169 | 24396 / 7681 / 71 |
| 4 | 57562 / 17196 / 155 | 33913 / 5674 / 57 | 55581 / 19212 / 169 | 36669 / 7682 / 71 |
| 5 | 47854 / 17196 / 155 | 27964 / 5673 / 57 | 57537 / 19212 / 169 | 27585 / 7681 / 71 |
| Median | 53726 / 17196 / 155 | 30412 / 5673 / 57 | 57537 / 19212 / 169 | 36669 / 7681 / 71 |

Typed median reductions: 43.39% elapsed, 67.01% allocated bytes, 63.23% allocation count. Record: 36.27%, 60.02%, 57.99%. No peak RAM or cloud savings claim.

Benchmark log SHA-256 8fab0312f62d404520586cf528fbcea8852b76674e7f76969c99256f932a39a6

## Local MCP stdio smoke

Five alternating rounds, each mode gets 500 calls alternating typed and record flow, 5000 successful tool calls total and four denied tool calls. Every response matched with/without cache and returned correct 42. Process creation, JSON and Python pipe overhead included.

| Round | Fresh ms | Cached ms |
|---|---:|---:|
| 1 | 113.130 | 111.463 |
| 2 | 125.460 | 112.418 |
| 3 | 120.653 | 106.187 |
| 4 | 115.307 | 112.205 |
| 5 | 118.029 | 118.437 |

Median 118.029 vs 112.205 ms, overlapping ranges, no robust overall MCP latency improvement established. No pressure or peak RSS measurement.

Smoke log SHA-256 cc4a7e2d5c3df281b29b8ae5356d96cc1f280107ba631d4b77904305d507b162

Reproduce on full checkout from experimental/workflow-planner/corebridge:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=4
go test -race -count=1 ./...
go vet ./...
go test -c -o /tmp/aevrix-workflow-cache-bench
for i in 1 2 3 4 5; do
  if [ $((i % 2)) = 1 ]; then modes='typed_fresh typed_cached record_fresh record_cached'; else modes='record_cached record_fresh typed_cached typed_fresh'; fi
  for m in $modes; do
    /tmp/aevrix-workflow-cache-bench -test.run '^$' -test.bench "^BenchmarkWorkflowBoundCache$/$m$" -test.benchmem -test.benchtime=100ms
  done
done
go build -o /tmp/aevrix-integrated-mcp ./cmd/aevrix-workflow-mcp
python3 mcp_bound_cache_smoke.py /tmp/aevrix-integrated-mcp
```

No billing or infrastructure changes.
