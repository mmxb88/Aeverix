# Advisory resource policy for adaptive grouping

Parent a14e0a1505b8060200a33cecb52c6cbf893807f5 (adaptive group candidate, NOT yet validated). New private host-only wrapper uses the existing ResourceSample, AdaptiveWorkers and workerAllowance; no new operating system reader, goroutine, cache, public ABI or MCP tool. One sample at each eligible operation boundary, not per row. Skip sampling for small collections (<16 rows), boolean keys, invalid input or canceled context; nil/unknown evidence disables optional indexing. Trusted caller supplies upper bound on concurrent workers. Require workers <= AdaptiveWorkers(sample), valid CPU observation and memory headroom >= (workers+2)*32 MiB. The extra 32 MiB is a conservative experimental planning margin beyond existing worker allowance, not measured scratch usage or a reservation. One, two, four workers require 96, 128, 192 MiB respectively, in addition to matching the existing CPU/worker policy. Do not dynamically change algorithms during a running operation on a new host sample; the underlying adaptive strategy still promotes on data distribution. Next operation resamples. This is not a hard CPU/RAM limit; no claim on Windows/macOS/cloud behavior, and missing cgroup evidence remains conservative.

The result, order, and object-budget debit are intended to match the reference; fuel varies with the selected algorithm and therefore remains an experimental private contract. Never expose host-dependent fuel success as deterministic portable semantics without a separate design. No default behavior changes.

## Validation plan — NOT EXECUTED

Four new tests: 12 policy boundary cases, 4 pressure transitions with one observation per eligible operation, nil/unknown fallback, no probing on invalid/small/canceled inputs, cancellation during callback and insufficient fuel with atomic object debit. Tests depend on previous adaptive group tests and helper; no Go execution or performance claims. Validate the parent first. Retain VM 21db228 as first validation priority; no additional PC job requested before existing queue resolution and distinct exact-SHA approval.

From experimental/workflow-planner/nativecore on the owner's offline Debian WSL2 relay (existing four locks, nonprivileged UID, Go 1.23.12, CPU 150%, RAM 1280 Mio):
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestAdaptivePolicy|TestNativeObject(AdaptiveGroup|CollectionResourcePolicy|ResourceAwareGroup))' .
go vet ./...
```
Then original 21-step validator before integration. No repeated benchmark, hosted runner, expense, merge, commercial/public change.
