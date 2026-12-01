# Private collection transformations

Parent 1e205d50fe334ab063ed99ce92147698671b4d64 (not yet locally validated). Extend the private collection dispatch with filter(list,literal path,scalar), sort(list,literal path,descending bool), group(list,literal path) and group_sum(list,literal key,literal integer sum). Copy the previous reference filter, stable insertion sort, grouping and scalar matching helpers. No optimized/indexed variant is selected by host resources. This preserves deterministic fuel across engines and platforms. Exact path checked at compile time, rechecked at runtime, bounded to depth and field-name limits; no dynamic paths, callbacks, object mutation, coercion or host access. Filter/sort preserve row schema and stable ordering; grouping preserves first occurrence and produces key/count or key/count/sum rows. Empty results retain their schema. Reject intermediate int64 overflow. Existing bounded constructor and trial object budgets apply. No public API, MCP, VM opcode or commercial change.

Four tests prepared: derived exact 66 fuel/50 nodes/320 bytes for a three-row pipeline; 32 generated sizes with both engines and one-short fuel refusals; invalid paths/types/overflow; 8 cancellation checkpoints and 640 concurrent calls. NOT EXECUTED. No performance claims. Validate all ancestors starting with JSON export/import, corrected bindings and queries, private output and initial collection integration. On user's Debian WSL2 only, after exact SHA approval:
```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNative(Collection|Object)' .
go vet ./...
```
Then original 21-step validator. No remote tests, GitHub Actions, fees, merge, repeated benchmarks or new PC job.
