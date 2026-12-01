# Coordinated controller: atomic dispatch gate and drain

Parent faf52b86dffafd2e7941af740334781a1523e4d7, unvalidated experimental controller. No default activation. Fix the snapshot/application race: take the active-worker count and apply the worker ceiling while holding the scheduler mutex, serializing with dequeue, completion, admission and Close. Lock order is controller -> scheduler -> dedicated BoundCache. The independent bound cache does not take the scheduler mutex. Avoid redundant locking/SetWorkerLimit calls; broadcast before releasing the scheduler mutex. Attachment now atomically checks idle/fixed state and sets an exclusive controller marker, rejecting duplicate attachments. Existing public ceiling setters still follow the trusted-host ownership contract: do not mutate them concurrently with this controller. Scheduler's internal plain Cache remains unmanaged. No interruption of active jobs; queue admission limits remain unchanged. This is synchronization of advisory policy, not physical RAM reservation or proof of deadlock freedom in arbitrary hosts.

## Validation prepared, not executed

Three new tests: four blocked active jobs drain under one-worker ceiling; a second concurrent 16-job admission fills the 32-job bound, extra admission rejects; queued cancellation, FIFO sequence/dispatch, all first-batch results, empty final accounting and three-fresh recovery. Concurrent duplicate attachment admits exactly one controller. 640 reused observations cannot accelerate recovery. Parent tests, existing scheduler/cache tests, race detector and full original validator required. No new Go test execution, compile, vet or performance measurements. No default integration; optional scratch flag remains advisory, and plain scheduler cache is not coordinated. Actual close races, admission/eviction contention, and external host ownership enforcement remain integration review concerns.

PC-only after VM 21db228 and ancestor approval, exact SHA separately approved, existing offline WSL2 relay and four locks:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestCoordinatedResource|TestAdaptive|TestBoundCache|TestScheduler)' .
go vet ./...
```

Then original 21-step validator before integration. No new PC job requested now, no remote tests, GitHub Actions, fees, benchmarks repeated, merges or commercial changes.
