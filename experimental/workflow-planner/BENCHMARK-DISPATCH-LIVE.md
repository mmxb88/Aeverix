# Adaptive dispatch with real core backend (experimental)

Baseline: 4b4c4fd5dc4b175b26c881032432bfd256d7737e. The opt-in host adapter calls core.AdaptiveWorkers with fresh samples during dispatch. The proposed MCP flag --adaptive-dispatch enables existing admission sampling and additional dispatch-boundary sampling. --adaptive-workers alone and fixed default retain their previous behavior. Initial admission caps the logical plan; later samples can only lower individual dispatch widths within it. Logical wave/output quotas and permissions unchanged. No hard CPU or RAM reservation or mid-task preemption.

## Executed targeted test scope

Linux amd64, Go 1.23.2, Intel Xeon Platinum 8573C, offline. Recovered public 0.0.29 source archive, replaced adaptive.go with exact experimental blob 60e1232889f9fea06a21a46decc0caeb202883b6; planner.go, execution.go, worker_limit.go and bridge.go matched the candidate baseline. The remaining experimental nativecore edits and complete bridge/MCP sources were not recovered locally, so this is NOT a full nativecore or MCP regression. Local bridge module uses the real 0.0.29 engine and scheduler, with the exact experimental resource reader. Three new tests pass with race detector; go vet passes. Eight real task results match fixed mode with simulated sample widths 1,2,1,4; permission and output-limit failures withheld results; live sample yielded widths 4,4 and two samples. No real memory pressure imposed. Full MCP integration test authored but NOT run, flag wiring not built locally. Do not merge or release until full checkout validation.

Test log SHA256: 2f4b78e22bc680cffeaeeddddb2a16baaa70a75191e70b411fca8f29e055f724.

## Benchmark (real engine, eight short programs)

Five grouped trials per mode, not alternating; GOMAXPROCS=4. Actual host samples vs a constant unknown-resource sample vs fixed. No initial MCP admission sampling included. Raw ns/op:

| mode | ns/op samples | median ns/op | median B/op | allocs/op |
|---|---|---:|---:|---:|
| fixed | 268421,275595,267496,262204,265160 | 267496 | 148883 | 1302 |
| live | 644741,436433,430200,468793,472094 | 468793 | 158476 | 1396 |
| pressure | 360535,371944,360716,406989,375227 | 371944 | 173053 | 1540 |

Benchmark log SHA256: 57504b2e1d799f5340ef6c194dd1b9882aa218587f4fc99485f8426eb1ba83b4.

Reproduce on full checkout (nativecore includes additional changes, results may differ):
    cd experimental/workflow-planner/corebridge
    GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -race -count=1 ./...
    GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go vet ./...
    GOMAXPROCS=4 GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -run '^$' -bench '^BenchmarkAdaptiveDispatchRealBackend$' -benchmem -benchtime=150ms -count=5

Live sampling adds material overhead for tiny tasks. Keep opt-in; evaluate a bounded per-workflow sampling interval with explicit freshness/pressure tradeoff before defaults change. No RSS, cloud, token or cost savings measured. No public or commercial release, Stripe/Render changes or new expense.
