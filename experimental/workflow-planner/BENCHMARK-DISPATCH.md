# Experimental adaptive dispatch evidence

Baseline source: bd56becf781f00fe4a2838b520815be7be14d056. The original execution.go, planner.go and go.mod blobs matched GitHub before editing. The new host-only WithWorkerLimit context API optionally samples a trusted callback at dispatch boundaries. It can split a logical wave into smaller batches but retains the original plan, preflight, per-task output allowance, total fuel, permissions, and dependency barriers. No mid-task interruption, hard RAM cap, or MCP flag integration. Fixed policy remains default. Callback must be fast and nonblocking. Unknown/low values fall back to one, excessive values are clamped. Plan.Waves is the logical plan, not a concurrency trace.

## Targeted local validation

Linux amd64 Go 1.23.2, Intel Xeon Platinum 8573C; standard library only. Isolated planner module containing exact planner.go and go.mod, modified execution.go, and the new helper/test files; existing test files and corebridge/nativecore were NOT present in this run. Five new test functions, two subtests and 32 combinations in the exhaustive test passed under the race detector. go vet passed. Tests check identical logical results, output allowances, preflight ordering, cancellation before dispatch, fail-closed behavior and opt-out.

Test log SHA-256: f4200e10c7c755a75e6008710aeed81020cfe2b98b948dc9957aea877df341d1.

Reproduce from experimental/workflow-planner (full checkout also runs existing tests):

    GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -race -count=1 -v ./...
    GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go vet ./...
    GOMAXPROCS=2 GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go test -run '^$' -bench '^BenchmarkWorkerLimit$' -benchmem -benchtime=150ms -count=5

## Synthetic dispatcher benchmark

Nine tasks, mock backend, five trials per mode. All modes are the candidate implementation, not a before/after comparison. Samples grouped by mode, not alternating. Callback returns a constant; no real CPU/RAM sampling or native VM. Backend recording slices contribute to allocations.

| Mode | ns/op (five trials) | Median ns/op | Median B/op | allocs/op |
|---|---|---:|---:|---:|
| Fixed | 7028, 7378, 8318, 7913, 7048 | 7378 | 7144 | 39 |
| Adaptive ceiling 4 | 7735, 7217, 7078, 7144, 7882 | 7217 | 7143 | 39 |
| Adaptive ceiling 1 | 7601, 8365, 7627, 8668, 8191 | 8191 | 7783 | 51 |

Benchmark log SHA-256: 9b169244dec5b00abd7f70260ffb7c8797a05dcc35c0938c33d64bd024fe18d9.

No speedup claim: fixed/full overlap; serial dispatch increases mock allocation and median time. Physical RAM, actual native VM, cloud performance, token and financial savings are unmeasured. Next gate: full planner regression, bridge/MCP integration with an explicitly trusted resource callback, real subprocess RSS and adaptive overhead measurement. No public release or commercial changes.
