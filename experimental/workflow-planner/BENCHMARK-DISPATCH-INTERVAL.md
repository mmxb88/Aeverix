# Bounded adaptive-dispatch sample reuse

Experimental host API only. Baseline 4dedb386cfbc560cdfc273cc655df87dcdf0ea16. The optional interval is 0–100 ms; zero preserves fresh sampling. A new context must be created per workflow. The cache stores only the last worker recommendation, with age measured from sample start. Slow samples are not reused beyond expiry. Clock regression refreshes. A mutex serializes concurrent callback invocations; no background goroutine. Initial admission remains separate. New pressure can be missed during the reuse window; this is not a memory reservation or hard resource cap. No change to worker ceiling, permissions, fuel or output policy. Existing MCP flags are unchanged; this API is not wired to the transport.

## Executed validation

Linux amd64, Go 1.23.2, Intel Xeon Platinum 8573C. Same targeted local bridge reconstruction as BENCHMARK-DISPATCH-LIVE.md: real public 0.0.29 engine, exact experimental adaptive reader, existing planner/bridge files, not full nativecore/MCP. Five new tests and three prior bridge tests passed with race detector and vet. Synthetic clock tests cover expiry, low/unknown resource fallback, backward clock, slow sampling and 64 concurrent callbacks. Real 32-task workflows matched fixed results, new contexts independently sampled, and zero interval performed eight reads. Full MCP and experimental core regression still required.

Test log SHA-256: 2fe3e2f432cd09e3f8cd44a6d4cb731c0dfa327531ea291097565df246dd12f8

## Benchmark: 32 short actual Go-engine tasks

Five rounds, alternating order fixed/fresh/cached and cached/fresh/fixed. GOMAXPROCS=4, actual SystemResources reads, fresh context per operation, no initial MCP admission included. All fifteen benchmark runs passed. Each cell gives ns/op / B/op / allocs/op / samples/op.

| Round | Fixed | Fresh adaptive | Cached 10 ms |
|---|---|---|---|
| 1 | 937471 / 613200 / 5197 / 0 | 1816583 / 651552 / 5567 / 8 | 1108786 / 618318 / 5249 / 1 |
| 2 | 985150 / 613326 / 5197 / 0 | 1734194 / 651488 / 5567 / 8 | 1146968 / 618233 / 5249 / 1 |
| 3 | 1057955 / 613223 / 5197 / 0 | 1803248 / 651650 / 5568 / 8 | 1260257 / 618247 / 5249 / 1 |
| 4 | 1035113 / 613291 / 5197 / 0 | 1762721 / 651513 / 5567 / 8 | 1181956 / 618178 / 5249 / 1 |
| 5 | 997142 / 613318 / 5197 / 0 | 1798775 / 651585 / 5567 / 8 | 1099565 / 618258 / 5249 / 1 |
| Median | 997142 / 613291 / 5197 / 0 | 1798775 / 651552 / 5567 / 8 | 1146968 / 618247 / 5249 / 1 |

Cached vs fresh: -36.24% median latency, -87.5% actual sampler calls, -5.11% median allocated bytes, -5.71% allocation count. Cached vs fixed: +15.03% median latency. These are short local workloads, not peak RAM, cloud costs or token savings. Actual pressure was not imposed; expiry pressure changes simulated. No claim for longer workloads.

Benchmark log SHA-256: b76e79e2166aae5874cb03d75ef68bae67c90b9cc7f2abf7e5ac1834bde68748

Reproduction (full checkout may differ from partial local scope):

    cd experimental/workflow-planner/corebridge
    export GOMAXPROCS=4 GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
    go test -race -count=1 -v ./...
    go vet ./...
    go test -c -o /tmp/aevrix-interval-bench
    for i in 1 2 3 4 5; do
      if [ $((i % 2)) = 1 ]; then modes='fixed fresh cached10ms'; else modes='cached10ms fresh fixed'; fi
      for m in $modes; do
        /tmp/aevrix-interval-bench -test.run '^$' -test.bench "^BenchmarkDispatchInterval$/$m$" -test.benchmem -test.benchtime=150ms
      done
    done

No public or commercial release, Stripe/Render changes or expense.
