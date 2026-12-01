# Optional shared resource observation window

Baseline 969e2ae8ae0e7b069abf30440d5f528604134675. The host may choose --resource-sample-interval=0ms through 100ms (default zero, previous behavior). When adaptive features are enabled, one serial session shares the latest resource observation across admission, adaptive dispatch and cache pressure decisions. Its age is measured from the start of the read; slow reads expire immediately and backward clock jumps trigger a fresh read. Cache recovery requires three distinct favorable observations, not three uses of the same observation. No background sampling or forced garbage collection. A reuse window can delay detection of new pressure; it is not a RAM reservation, latency deadline or physical memory limit. Permissions, fuel, output limits and host ceilings are unchanged.

## Validation scope

Linux amd64 Go 1.23.2, offline, on the partial reconstructed core/bridge checkout used previously. Baseline main.go and cache_pressure.go matched the GitHub blobs. Twenty available top-level bridge/MCP tests passed under race detection, including four new tests for expiry, backward time, slow sampling, distinct recovery and configuration bounds. Go vet and MCP build passed. Full experimental branch regression remains pending. Pressure transitions were simulated, not induced on the host.

Race log SHA256 19d4d3409f56debf962c6deabd0fae036f1df9c746ee460a20ea9dcc7f072a8d.

## Local MCP smoke

Five alternating pairs of 500 tool calls, alternating typed/record workflows, with four-worker ceiling, adaptive dispatch and adaptive cache enabled. Both modes use the same executable and identical request streams. Compare zero vs 10 ms observation reuse. All 5000 tool calls succeeded, output value 42 verified and stdout identical within each pair. Three invalid flag configurations refused. Wall clock includes process and JSON overhead.

| Round | 0 ms elapsed ms | 10 ms elapsed ms |
|---|---:|---:|
| 1 | 153.237 | 99.517 |
| 2 | 137.798 | 99.409 |
| 3 | 132.696 | 91.502 |
| 4 | 148.965 | 86.161 |
| 5 | 159.604 | 104.307 |
| Median | 148.965 | 99.409 |

Median elapsed reduction 33.27% for this workload. No general workload, peak RSS, cloud cost or token savings claim. Smoke log SHA256 8d5eee9b79023bee1ed08f3b479cf4d38570e3bd7c15ac0095512a47dd6da8b0.

Reproduce on complete checkout (results may differ):

```sh
cd experimental/workflow-planner/corebridge
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=4
go test -race -count=1 -v ./...
go vet ./...
go build -o /tmp/aevrix-resource-window-mcp ./cmd/aevrix-workflow-mcp
python3 mcp_resource_window_smoke.py /tmp/aevrix-resource-window-mcp
```

No release, billing or infrastructure changes.
