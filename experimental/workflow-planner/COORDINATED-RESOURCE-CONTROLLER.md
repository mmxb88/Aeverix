# Opt-in coordinated resource controller

Parent c61e05836e83c170390b6f0f57bf3512451c0c9b. Builds on the unvalidated pure planning candidate; validate parent first. Private host-only controller applies advisory worker targets to a dedicated fixed Scheduler and retention targets to a separate host-owned BoundCache. Scheduler's internal plain Cache is NOT managed here. No default or existing host wiring changes. Host must own both components exclusively for ceiling changes and supply fresh monotonic observation IDs; reused observations retain IDs. Start one worker, zero retention, scratch disabled. Reductions take effect immediately (subject to active jobs draining); no optional growth during a reduction. Three consecutive fresh identical target vectors required for increases; reuse cannot count. Unknown evidence, lower target, or draining reduce optional work per planner. Apply worker reductions and cache reductions before increases, do not force GC, do not invalidate immutable handles. Closed scheduler causes terminal controller error and disables optional cache/scratch. The scratch flag is advisory and is not wired to collection algorithms. The controller never starts a sampler, background task or scheduler monitor. Not a global memory reservation; actual worker activity can change between observation and application. No physical CPU/RAM guarantees.

## Validation plan (not executed)

Four tests prepared: repeated IDs and three-fresh recovery, immediate cache eviction, changing targets, unknown evidence, invalid IDs/configuration, terminal close. Parent boundary and grid tests remain mandatory. Existing scheduler/cache regression and original 21-step validator required. No Go compile, test, vet or benchmark executed. A further live-drain and concurrent admission test is required before host integration. Do not replace existing scheduler or MCP cache policy yet.

PC-only validation after VM 21db228 and parent approval, existing isolated WSL2 protections, exact SHA approved separately:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestCoordinatedResource|TestAdaptive|TestBoundCache)' .
go vet ./...
```
No new PC task requested now; no remote tests, fees, hosted runner, merge, benchmark repeats, public/MCP or commercial changes.
