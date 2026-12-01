# Explicit indexed collection join

Base c6498391303c1459c1946cbdfd4c9127aed1a630, native reference join validated PC 21/21 (633 race events, 6/6 targeted). Evidence README in d8694340, archive hash reported b889bcb0e8f349877619cf9c4fac3838d2ebfea506715278bee37d58165a72ea. Preserve reference operation and all its fuel semantics. Add private object_list_join_indexed with identical type and result contracts, explicit choice, no host-dependent selection. Import experimental kernel from 086a3dc7 unmodified. Right-key hash index bounded to 64 entries, fixed chains, never iterate map; duplicate ordering preserved. Additional temporary allocation and hash costs are not physical resource reservations; scratch flag is not enforced here. Exact fuel reference L+R+L*R+2*M, indexed 2*(L+R)+3*M. For 64x64 no matches 4224 vs256, 64 matches4352 vs448; small 2x3/3 matches 17 vs19, so indexed not always better. Both use full identical logical object budgets; no partial result on failure. Public guard uses same dispatcher, local homonyms permitted. No opcode renumbering, public API, MCP, default behavior or commercial changes.

Five new targeted tests prepared, not executed: exact fuel, original path unchanged, 450 seeded differential kernel fixtures, 64x64 boundaries and 31 cancellation polls, public guard/local precedence, 640 calls under concurrency. New narrow comparison benchmark prepared for 4/64 rows with/without matches, measuring ns/op, B/op, allocs/op only; not run here. No performance claim. PC only, exact approval, four locks, UID995, Go1.23.12, read-only sources, offline, CPU150%, RAM1280MiB.

```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestNativeCollectionIndexedJoin' .
go vet ./...
```
Then original validator from checkout root with exact new SHA:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop on first failure. Only after success and separate local approval, optionally run the NEW benchmark (not historical):
```sh
cd experimental/workflow-planner/nativecore
go test -run '^$' -bench '^BenchmarkNativeCollectionIndexedJoinNew$' -benchmem -benchtime=200ms -count=5 -cpu=1 .
```
Treat as exploratory comparison, not paired randomized evidence or production RSS. Archive exact SHA/tree, logs, statuses, resource metrics and hashes. No remote tests, no historical benchmark, fees, Actions, merge, promotion or commercial changes.
