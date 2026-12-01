# Private fused filter/project transaction

Parent c0c2767e076d1e5a1141698168aeb384a7cfbbf4. Independent of pending indexed/adaptive variants. Factor list reservation into one shared private helper. Existing materializing constructor still performs identical schema checks, logical charges, row fuel and final cancellation check; it still copies the input slice. New filter/project transaction uses a bounded temporary view of selected immutable row pointers, avoids the explicit intermediate list slice copy and never returns that view. The original projection builds the final rows. The entire transaction uses a trial budget; the separately committed public-style reference calls are compared using a transactional wrapper. Preserve intermediate logical cost and fuel (no refunds), order, canonical schema and results. Cooperative cancellation and zero partial output on failure. No guarantee of fewer physical allocations until Go escape analysis and benchmarks confirm it.

## Derived expected logical costs (not test results)

For the three-row nested fixture with two matches and one projected int field: filter costs 11 nodes/40 bytes; projection costs 9 nodes/36 bytes; combined 20 nodes/76 bytes and 9 fuel. No match: 2 nodes/0 bytes, 3 fuel. All rows matched: 29 nodes/114 bytes, 12 fuel. Two matches and two projected columns: 24 nodes/112 bytes, 11 fuel. These are logical costs, not physical memory.

## Validation plan (not executed)

Four new targeted tests: exact budgets and one-less rejection; 1200 seeded differential comparisons (300 fixtures × two column sets × ample/restricted budget); 17 deterministic cancellation checkpoints and invalid paths/types; 640 concurrent calls. New focused microbenchmark compares transactional reference and fused variant; no previously measured benchmark repeated. Existing regression tests are required because list construction helper is factored out. No Go compilation, tests, vet or benchmark claimed. Keep existing reference default and private candidate separate until approved validation. VM 21db228 remains first; no new PC job before current queue resolution and exact SHA approval.

From experimental/workflow-planner/nativecore using existing offline WSL2 protections:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObject(List|FusedProject|Edit|Replace)' .
go vet ./...
go test -run '^$' -bench '^BenchmarkNativeObjectFusedProject$' -benchmem -count=5 .
```
Then original 21-step validator before integration. Benchmark after correctness only; compare allocation bytes/op and allocs/op as well as timing, not RSS. No hosted runner, fees, merge, commercial, public or MCP changes.
