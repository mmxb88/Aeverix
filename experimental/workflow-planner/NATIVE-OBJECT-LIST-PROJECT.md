# Private collection projection and stable sort

Independent research continuation of c06307234bcd936c010dc0dcbc195043ac495ccf. Projection selects 1..16 scalar properties by exact nested paths and explicit output field names, constructs a canonical schema and fresh immutable rows, and charges the complete rows and result list atomically. One fuel unit per selected field and per result row; empty projection preserves the derived schema. Duplicate names and unknown or non-scalar paths reject. Sorting accepts int64 or string keys; strings use Go bytewise lexicographic order, not locale collation. Stable insertion sort, ascending or descending, with one fuel unit per key extraction, comparison and result row. Equal keys preserve original order. At the 64-row limit at most 2016 comparisons, 2144 total fuel units, no unbounded sort. New list charges full logical result size; shared rows remain immutable. Cancellation is cooperative, object budget is committed only on success, consumed fuel is not refunded. Trusted constructor-created input only. No grouping, new syntax, engine integration, public API or MCP exposure.

## Actual isolated validation

Linux amd64, Go 1.23.2, GOMAXPROCS=2, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off. 15 Go files, including 13 predecessor files checked by Git blob hash, no stubs. Six new tests and 16 regression tests.
- go test -race -count=1 -v ./... PASS, 22 top-level tests.
- go vet ./... PASS.
- 22 deterministic cancellation checkpoints (10 projection, 12 sort); exact one- and two-column projection budgets, stable ascending and descending duplicate-key order, UTF-8 bytewise ordering, 64 reverse-sorted rows accepted with 2144 fuel and rejected with 2143, atomic budget failures.
- native_object_list_project.go blob 33dab667628524fe747683f222a8d3f44d20edb3
- native_object_list_project_test.go blob e83ab86d2255ac52484165d4d819595e94d94486
- race log SHA256 67111bf371934e42b92c0c27e6c2cd5e20418ce172bd7ae31e055ee2b27e20b8.

Not full engine validation and no speed or RAM improvement claimed. VM validation remains first; no new PC job requested. Before eventual integration approve exact candidate separately under existing isolated WSL2 relay, CPU 150%, RAM 1280 Mio, Go 1.23.12, four locks, nonprivileged UID, network isolation. From experimental/workflow-planner/nativecore:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObject(List|Edit|Replace)' .
go vet ./...
```
Then original 21-step validator for exact approved SHA. No repeated cache benchmark, hosted runner, fee, merge or commercial change.
