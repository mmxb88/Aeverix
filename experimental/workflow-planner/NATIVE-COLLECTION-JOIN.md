# Private collection inner equijoin

Base 7a8fc435449d9c21260d54ce89cacee6019f8119, integrated controller validated PC 21/21. Add only object_list_join(left,right,"left.path","right.path"), private typed dispatch. Reference nested-loop kernel copied byte-for-byte from independent research 62e3b31 (not separately validated). Same scalar key types int/bool/string, literal paths, checked both statically and at runtime. Nested output fields left/right separate namespaces. Preserve all duplicate matches left-major/right-minor, no coercion/truncation. No result above 64 rows, 2048 nodes, 256 KiB logical bytes or per-object limits. Full output creation/import debit uses trial budget; failure or cancellation returns no partial collection and no committed join debit. Fuel includes key extraction, every comparison, each constructed row and result validation. No host-dependent indexed algorithm, no new opcode, no change to existing public boundary mechanism (nativeCollectionCall includes new name; same public guard and local function precedence). No new public API, collection JSON export, host access or commercial integration.

New tests prepared (not executed): six tests for exact pipeline 68 fuel/75 nodes/450 bytes, one-short boundaries, scalar key types/nested paths/empty/composition, rejections and public guard, 64x64 scan and 64-match budget, atomic rejection of 65th match and cancellation, 64 generated size pairs x two engines, 640 concurrent calls. No performance claims; worst-case no-match kernel fuel 4224, 64 matches 4352. PC only, exact SHA approved separately, four locks, offline UID995, Go1.23.12, CPU150%, memory1280MiB. No old SHA or historical benchmarks rerun.

```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestNativeCollectionJoin' .
go vet ./...
```
Then from approved checkout root original validator:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop on first failure; archive exact tree, logs, exit statuses, cgroup metrics and SHA256. No remote tests, GitHub Actions, fees, merge, promotion or commercial changes. Full validator is regression on new code, not historical benchmark.
