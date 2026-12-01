# Resource-adaptive grouping with reference-equivalent fuel

Base d326f5973e145afe869ce6e4a4ededc0f0f7a6c1 reported validated by owner: 5/5 targeted and 21/21, archive pending. New private operations object_list_group_adaptive / object_list_group_sum_adaptive. Same reference type contract, output order, logical object budget and successful fuel. No change to existing operations. Only trusted host context may attach the integrated controller; default no-controller fallback is linear. At >=16 rows with int/string keys, allow one temporary hash index only if controller's last admitted scratch policy allows and scheduler not closed. Boolean/small lists use linear, no scratch borrowing. Threshold is heuristic, not benchmark validated. Controller mutex -> scheduler mutex, lease release under controller mutex; pressure and Close revoke new admission, not existing execution. This limits only adaptive-group index concurrency, not explicit indexed operations or all physical scratch. No public API, host-dependent output, new sampling or production wiring.

Index computes reference search cost from group ordinal (found i+1, absent current group count), bulk debits before updating. Same success fuel, one-short rejection, object budget; logical comparison debit is not measured work. Cancellation polling granularity can differ; both discard partial results. Linear path charges per comparison as reference. Private VM/machine batch debit validates bounded count and context, no fuel bypass. Existing code paths unchanged. Five new tests prepared, NOT EXECUTED: gate/lease/pressure/recovery/close; 390 fixture/mode pairs (65 lengths x 3 cardinalities x 2 aggregates) each both kernels and one-short; actual language parity and guard; cancellation and 640 concurrent calls. No gain of physical CPU/RAM claimed. No historical benchmark.

PC only exact SHA approval, four locks, UID995, offline read-only source, Go1.23.12, CPU150%, RAM1280MiB:
```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestNativeCollectionAdaptiveGroup' .
go vet ./...
```
Then original 21-step validator from approved checkout root:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop first failure. Archive exact tree, logs, exit statuses, cgroup metrics and hashes. No remote tests, old SHA replay, benchmarks, Actions, fees, merge, promotion or commercial changes.
