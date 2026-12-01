# Experimental adaptive collection grouping

Based on f3ade642fcfe075e4212541b560b5d774505a3fa. Private experimental candidate. Reference and always-indexed variants remain unchanged. Starts in linear mode. After introducing at least eight distinct keys, promotes once only if at least eight input rows remain and allowIndex is true. Starts map capacity at the current number of groups, not the total number of rows. The threshold is a hypothesis, not a calibrated optimum. allowIndex is an explicit caller-owned policy, not a hardware or memory-pressure measurement. No automatic public dispatch or engine/MCP integration.

Each source read, linear comparison, map probe, map insertion (including backfill), constructed output row and validated result row is charged. No map iteration, no order change, identical object budgets for successful results, checked int64 overflow, atomic object debit, no fuel refunds. Actual CPU/heap costs are not equivalent to logical instruction counts.

## Derived fuel expectations (not execution results)

64 distinct rows: reference 2208; always-indexed 256 under its different metering; adaptive 340 (64 source reads + 28 initial comparisons + 8 backfill insertions + 56 probes + 56 insertions + 128 output operations). 64 identical rows: adaptive 129, same as linear. Four distinct rows: 18, same as linear. Disabling indexing retains linear metering. Empty input charges no fuel and one object-list container node. Counts do not imply measured latency or RAM improvement.

## Validation plan — NOT EXECUTED

Four tests prepared: 1800 seeded differential comparisons (three key types, 150 trials, count/sum, index enabled/disabled), exact promotion boundary and fuel, 344 cancellation points, signed overflow after promotion, atomic budget and 640 concurrent operations. New optional comparative benchmark covers six cardinality scenarios and four strategies. No code execution, compile, Go Vet or benchmark result claimed for this SHA. Keep reference default pending measurements. VM 21db228 remains priority. Do not start another PC job before existing approvals and separate exact-SHA approval under existing offline WSL2 protections.

From experimental/workflow-planner/nativecore:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectAdaptiveGroup' .
go vet ./...
go test -run '^$' -bench '^BenchmarkNativeObjectAdaptiveGroup$' -benchmem -count=5 .
```
Original 21-step validator before integration. New benchmark only after correctness, retain raw data; do not repeat historical cache benchmarks. No hosted runner, fees, merge, commercial or public change.
