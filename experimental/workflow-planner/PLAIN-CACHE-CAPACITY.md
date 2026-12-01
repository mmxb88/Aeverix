# Private plain compilation cache capacity

Independent candidate based on validated interpreter cb14720a6e2197ef4877e06d5b97500c0d4d55b6, not the pending resource controller. Adds private Cache.setMaxEntries(0..16), preserving zero-value default 16, existing source and instruction bounds, LRU semantics, and compile-miss serialization. Zero disables retention; a compilation finishing after reduction consults the current capacity under the existing cache mutex. No compileMu acquisition for resize. Detached entries clear metadata references; immutable program handles remain valid. Explicitly does not guarantee immediate physical RAM reclamation or reduced compilation cost. Disabled retention can increase repeated compilation and latency.

The scheduler can use its existing cache with this opt-in capacity, but no production caller or controller is wired. A later integration must allocate a combined retention ceiling across both caches rather than duplicate the budget. The previous coordinated drain test deliberately holds the plain cache lock during policy application; connecting both caches requires a different deterministic test barrier and careful lock-order review. Avoid merging the experimental branches blindly.

## Validation plan — NOT EXECUTED

Four new tests: default ceiling, LRU shrink and recovery, invalid values, retained handle validity, blocked in-flight compilation versus zero retention, 8 concurrent actors x64 iterations (64 resize operations and 448 execution attempts), exact metadata and link accounting under lock, scheduler results with capacities 16/0/1. Existing plain cache and scheduler regression tests also required. No Go compile, tests, vet, benchmark or measured RAM/CPU improvements claimed.

PC-only after VM 21db228 approval and separate exact SHA approval. Existing isolated WSL2 protections:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestPlainCacheCapacity|TestCache|TestScheduler|TestAdaptive)' .
go vet ./...
```
Then original 21-step validator. No new PC job triggered, hosted runner, remote test, fee, repeated benchmark, merge or commercial change.
