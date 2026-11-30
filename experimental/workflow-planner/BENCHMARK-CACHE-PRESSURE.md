# Optional cache pressure control

Baseline d358766738489dcc0e42eee6f76525163753aabb. Host-only --adaptive-cache requires --bound-cache and starts retention at zero. On admitted typed/record calls with emit granted, unknown or <64 MiB observed memory headroom targets zero, 64–<128 MiB targets min(4, host ceiling), >=128 MiB targets host ceiling. Lower targets apply immediately; a higher identical target requires three consecutive observations. The thresholds are heuristics, not measured safe memory reservations. No idle monitoring, forced GC, mid-workflow cache resizing or guarantee of physical memory savings. When adaptive workers also sample at admission, both policies share that observation. No changes to plain/legacy workflow policy or default flags.

## Validation

Go 1.23.2 Linux amd64, GOMAXPROCS=4, offline, using the partial reconstruction from prior work. Baseline cache, adaptive reader, typed/record MCP handlers and main blobs matched GitHub before changes. 16 available top-level bridge/MCP tests passed under race detection, including three new tests covering 75 simulated threshold transitions, actual cache eviction, unchanged responses and denied emit, shared sampling and unchanged worker ceilings. Vet and MCP build passed. Full experimental branch regression remains pending; no actual memory pressure was induced.

Race log SHA256 511340000ddce4296de1720f1a7b307cbbdda9122d47cf46b8333ddcbf70a65f.

## Local MCP smoke timing

Five alternating pairs of 500 calls (typed and record alternated, same two-task source/sink, one worker, fuel 200, output 100, emit granted, cache enabled). Same binary, compare fixed and adaptive cache flags. 5000 successful calls, all stdout byte-identical, result 42 verified, missing --bound-cache rejected. Wall-clock process and JSON overhead included, not an isolated sampler benchmark.

| Round | Fixed ms | Adaptive ms |
|---|---:|---:|
| 1 | 104.533 | 149.906 |
| 2 | 80.165 | 139.058 |
| 3 | 93.470 | 139.579 |
| 4 | 78.129 | 149.034 |
| 5 | 86.123 | 138.402 |
| Median | 86.123 | 139.579 |

Adaptive mode is slower on this short workload; defaults remain unchanged. No RSS measurement in this trial, no memory saving or cloud cost claim.

Smoke log SHA256 df9115c784f6156766302a873a0be61125560c401a3dcbbd04f6de2468994fa5.

Reproduce with local Go in corebridge: go test -race -count=1 -v ./...; go vet ./...; go build -o /tmp/aevrix-pressure-mcp ./cmd/aevrix-workflow-mcp. Generate 500 alternating typed/record requests using request and tasks from mcp_bound_cache_smoke.py, preceded by initialize and notifications/initialized. Alternate five runs per mode with --workers=1 --fuel=200 --output-bytes=100 --allow-emit --bound-cache, adding --adaptive-cache for the adaptive mode. Compare stdout byte-for-byte and record process elapsed wall time. Full checkout may differ.

No release, billing or infrastructure changes.
