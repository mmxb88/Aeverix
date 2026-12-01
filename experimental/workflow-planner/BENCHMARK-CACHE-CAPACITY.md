# Host-configurable bound cache retention

Baseline 68e43bf48d145e57390dcf422b8278593b0ba45c. BoundCache.SetMaxEntries permits 0 through 16 retained programs, under its metadata lock. Reduction evicts least recently used entries immediately, zero drops the map and list, in-flight compilation respects the latest insertion ceiling. Previously returned handles remain usable; no promise of GC, freed physical RAM, or revocation. Existing source/instruction bounds and permission-aware keys remain unchanged. Default cache remains off; when enabled, default retention is 16. Host CLI --bound-cache-entries configures initial capacity; no new tool argument or automatic pressure response.

## Validation

Go 1.23.2 Linux amd64; partial reconstruction used in previous benchmarks, with exact baseline cache, native_inputs.go, check.go, typedflow.go, records.go and MCP main blobs. Full experimental checkout not available. All available local core packages, bridge and MCP tests passed under race detector; vet and MCP build passed. Two new tests cover LRU, invalid capacities, zero retention, existing handle execution, re-enable and eight concurrent goroutines (256 operations). Three 100-call paired MCP smoke rounds, 600 successful calls and four permission denials; response parity confirmed. Five additional alternating capacity trials, 1800 successful calls and byte-identical stdout; out-of-range flags rejected before processing.

Core race log SHA256 42f5c9c01b1755d20d37e9c7d6906fe56c5d0d872c69101f477e9af96c436a34.

## RSS and elapsed time

Each process receives 120 typed/record calls, cycling twelve distinct source programs of 120 let statements and one shared sink. One worker, GOMAXPROCS=4, cache enabled, capacities 0/4/16, order reversed on alternating rounds. GNU time reports maximum RSS in KiB and elapsed seconds to 0.01 s. Same binary, identical inputs.

| Round | 0 KiB / s | 4 KiB / s | 16 KiB / s |
|---|---|---|---|
| 1 | 8376 / 0.11 | 8760 / 0.11 | 8312 / 0.06 |
| 2 | 9016 / 0.11 | 8696 / 0.12 | 8504 / 0.06 |
| 3 | 8688 / 0.10 | 8896 / 0.10 | 8092 / 0.06 |
| 4 | 8632 / 0.09 | 8888 / 0.10 | 8568 / 0.05 |
| 5 | 8896 / 0.09 | 8632 / 0.10 | 8568 / 0.06 |
| Median | 8688 / 0.10 | 8760 / 0.10 | 8504 / 0.06 |

Capacity 16 covers this repeated corpus; smaller caches recompile. Median elapsed 40% lower at 16 versus 0 or 4 in this workload. RSS ranges overlap for capacity 0 vs 16; reduced retention did not reduce peak RSS in this trial. No physical memory saving, cloud cost or token claim. No automatic tuning or production default changes. Log SHA256 c02914e351720151025c2b557bf79efb7444aa73d195cb058329a6dfcda211fd.

Reproduce on full checkout (results may differ):

```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
go test -race -count=1 ./...
go vet ./...
cd ../corebridge
go test -race -count=1 ./...
go vet ./...
go build -o /tmp/aevrix-capacity-mcp ./cmd/aevrix-workflow-mcp
python3 mcp_bound_cache_smoke.py /tmp/aevrix-capacity-mcp --count 100 --rounds 3
python3 mcp_cache_capacity_smoke.py /tmp/aevrix-capacity-mcp
```

No release, billing, Stripe or Render changes.
