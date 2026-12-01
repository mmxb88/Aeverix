# Explicit optimized collection transformations

Base c99b5ad6e208eb45089e5839e5011e5cd8968af6: indexed join reported successful PC validation by owner; evidence archive verification pending at time of development. No performance gain claimed. Import the binary-insertion sort kernel from de81a58 and indexed grouping kernel from f3ade642 byte-for-byte, not their previous independent test dependencies. Three explicit private operation names: object_list_sort_binary(list,literal path,descending), object_list_group_indexed(list,literal key), object_list_group_sum_indexed(list,literal key,literal int sum). Identical type contracts, output, stable order, atomic object budgets and permissions as reference variants. Existing names and fuel unchanged. No automatic host-dependent dispatch, no public API or MCP exposure; same private boundary dispatcher rejects new names except declared local homonyms. Binary sort counts key reads, comparisons, result validation; moves bounded at 64 rows. Indexed grouping counts source rows, index probes, constructed and validated results; first occurrence order, exact scalar keys, intermediate int64 overflow checks. Hash-map scratch is bounded by logical item cap, not physical memory reservation. No measured speed or RAM gain.

Derived kernel examples: 64 reverse sorted rows 2144->506 fuel; 64 distinct groups 2208->256. Small or already ordered lists can favor reference; no automatic selection. Five tests prepared NOT EXECUTED: exact language pipeline (67 vs reference 66 fuel, 50 nodes/320 bytes), 800 stable-sort and 1200 grouping differential comparisons over 600 fixtures, 64-row boundaries, one-short budgets and 64 cancellation polls, public boundary and local homonyms, permissions and overflow, 640 concurrent calls. No benchmarks added or executed. Prior tests remain unchanged.

PC only after exact SHA approval, four locks, UID995, offline, read-only, Go1.23.12, CPU150%, memory1280MiB:
```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestNativeCollectionOptimizedTransforms' .
go vet ./...
```
Then original 21-step validator on exact new SHA from root:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop at first failure; archive exact tree, logs, cgroup metrics and hashes. Do not rerun old SHA or historical benchmarks. No remote tests, GitHub Actions, fees, merges, promotion or commercial changes.
