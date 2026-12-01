# Private shared retention budget for the two compilation caches

Parent 48e36f4ad4fbd6123583dbccbf2762658f021c69 (plain cache capacity candidate, not yet tested). Opt-in partition of the historical 16 retained programs, 128 KiB source/key bytes and 32768 retained bytecode instructions. Host chooses total slots (0..16) and plain-cache share (0..total); remaining slots belong to BoundCache. Source/key byte and instruction ceilings are proportional to each share of 16 slots. Example 8/8: 65536 bytes and 16384 instructions per cache. 2/2 at total 4: 16384 bytes and 4096 instructions per cache. No automatic borrowing or global LRU; each existing LRU remains independent. No changes to program keys, permissions, per-execution fuel or trust boundaries. Retention only, not live program handles, compilation scratch, physical RAM or process limit.

Both cache mutexes are acquired in fixed plain -> bound order for attachment, repartition and coherent snapshots. Existing individual cache operations take only their own mutex; no compilation lock acquired by repartition. Each insertion obeys current per-cache quotas and bypasses retention if the compiled program cannot fit, including in-flight compilation after repartition. Direct capacity changes on attached caches reject to prevent bypass; attachment is exclusive and permanent for the pair lifetime. No public wiring or changes to default standalone cache limits. A future coordinated controller must call the shared owner rather than direct capacity setters; existing drain tests holding cache.mu require a new barrier.

## Validation plan — NOT EXECUTED

Four new tests prepared: 153 slot partitions, filling each cache, exact coherent ceilings, invalid updates, eviction and saved handle validity; source/instruction-size rejection of retention; in-flight compilation and duplicate ownership; 512 concurrent operations (64 partitions, 448 executions). Existing plain and bound cache, scheduler and adaptive regression tests required. No compilation, Go tests, vet or performance measurements performed. Tests only on user's Debian WSL2 after VM 21db228 priority, parent validation, and separate exact SHA approval. The source-size fixture uses whitespace padding; if the language parser rejects a fixture, correct the fixture on a new candidate without weakening compiler checks. Physical savings and cache-hit/latency tradeoffs remain unmeasured.

```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^(TestSharedCacheBudget|TestPlainCacheCapacity|TestCache|TestBoundCache|TestScheduler|TestAdaptive)' .
go vet ./...
```
Then original 21-step validator before integration, existing four locks and offline local protections. No new PC job triggered now, remote tests, GitHub Actions, fees, repeated benchmarks, merge, public API or commercial modification.
