# Adaptive native collection join

Base 7fd9d355d12328ab31729e3d36ca5917b297cfac, PC validated 5/5 and 21/21 for adaptive grouping, evidence README at e0eaff82128d707ed2e217c687d38f0f0183b200. New private operation object_list_join_adaptive uses the same static types as the reference and the existing trusted controller context. No host context, denied/busy scratch, pressure, closed scheduler, bool key or small input: existing reference join. Minimum 8 left and 16 right rows, int/string key, one shared scratch lease with adaptive grouping. These thresholds are unmeasured heuristics. No second pool or runtime/MCP/public API enablement. Existing explicit indexed and reference operation unchanged.

Indexed variant builds the right-side ordered chains and debits reference comparison gaps before each matched row, then trailing unmatched suffix. This preserves reference logical fuel L+R+L*R+2*M, matching order, object budgets, and fuel failure position relative to row creation. No map iteration. Index preparation is bounded and polls cancellation; bulk debit and cancellation polling granularity can differ. Does not physically reserve RAM or limit explicit indexed operations. No measured performance claim. Both kernels commit object budgets only on success. Limits still 64 results, 2048 nodes and 256KiB per list, individual object and cumulative limits.

Five tests prepared NOT EXECUTED: shared scratch gate with grouping, 450 seeded differential fixtures including errors and one-short fuel, 64x64 exact limits (4224/4352 logical fuel), 32 cancellation points, both engines with/without host and under pressure, 640 concurrent calls, public boundary and local name precedence. PC only with four locks, explicit exact SHA approval, Go1.23.12, UID995, offline read-only, CPU150%, RAM1280MiB.
```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestNativeCollectionAdaptiveJoin' .
go vet ./...
```
Then original validator from approved checkout root:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop at first failure, preserve exact tree, logs, exits, metrics and hashes. No historical benchmark, remote test, old SHA replay, Actions, costs, merge, promotion or commercial changes.
