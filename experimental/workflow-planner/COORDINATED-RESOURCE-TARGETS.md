# Coordinated resource targets (private experimental policy)

Based directly on the validated native interpreter SHA cb14720a6e2197ef4877e06d5b97500c0d4d55b6. Independent of the unvalidated VM, collection and adaptive-index branches. Existing scheduler, cache and collection defaults unchanged.

Calculate advisory targets for worker dispatch, bound-cache retention and optional scratch work from the same trusted observation. Reuse AdaptiveWorkers, MaxSchedulerWorkers, MaxCacheEntries and workerAllowance. Prioritize workers. If currently active workers exceed the new ceiling, disable all optional growth until they drain; do not assume lowering the ceiling interrupts running jobs. Unknown memory or invalid CPU evidence returns conservative one-worker/no-cache/no-scratch recommendations. Invalid trusted host configuration rejects. Keep one base 32 MiB allowance plus 32 MiB per planned worker; only then allocate distinct planning margins: 32 MiB for up to 4 cache entries, 64 MiB for larger cache capacities, and another 32 MiB for optional scratch. Cache takes priority over scratch. Thresholds are a provisional policy choice, not measured memory requirements. Observed memory headroom may already include current usage; do not credit it back. No global resource reservation, runtime integration, forced GC or physical memory limit. No changes to existing cache hysteresis or scheduler draining. No claim of improvement on any OS or cloud.

A future host integration must apply reductions before increases, reuse the existing three-fresh-observation cache recovery rule, account for live/in-flight allocations, and never alter portable fuel semantics based on host resources. This pure policy does not execute those actions.

## Illustrative targets (derived, not observed)

CPU capacity 4, configured worker ceiling 4, cache ceiling 16, no excess active workers:
- 16 MiB headroom: 1 worker, zero cache, no optional scratch.
- 160 MiB: 4 workers, zero cache, no optional scratch.
- 192 MiB: 4 workers, 4 entries, no optional scratch.
- 224 MiB: 4 workers, 16 entries, no optional scratch.
- 256 MiB: 4 workers, 16 entries, optional scratch allowed.

## Deferred validation — not executed

Three tests prepared: 16 boundary cases, 6 invalid configurations, 221000 combinations checking ceilings, conservative fallback, draining and no overlap of modeled optional margins. No Go compilation, tests, vet, benchmarks or hardware measurements performed. VM 21db228 remains first. No new PC job before existing queue resolution and explicit SHA approval. Then run on the existing protected offline Debian WSL2 relay:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestCoordinatedResourceTargets|TestAdaptivePolicy)' .
go vet ./...
```

Then original 21-step validator before any integration. No previous benchmark repeated, no remote compute, hosted runner, fee, merge or changes to Professional, Stripe, Render, public interfaces or MCP.
