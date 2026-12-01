# Host-only collection algorithm advice

Parent d326f5973e145afe869ce6e4a4ededc0f0f7a6c1, PC validation reported successful, archive pending. Pure private advisor, not wired to runtime or public APIs. Host chooses explicit operation before compilation; no automatic change of fuel semantics. Binary sort at 16 rows, indexed grouping at 16 rows only when coordinated scratch advice permits, indexed join at both sizes >=8 and Cartesian product > L+R+min(product,64). These are unmeasured heuristics, not physical memory reservations or guaranteed speedups. Existing operations unchanged. Four tests prepared, not executed: boundaries, pressure, 1,267,500 grid combinations, invalid inputs. No benchmark.

PC only, exact SHA approval, four locks, UID995, Go1.23.12, offline, source RO, CPU150%, RAM1280MiB.
From nativecore:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestCollectionAlgorithmAdvice' .
go vet ./...
```
Then original validator from root with approved SHA:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop on failure, archive evidence. No old SHA retest, benchmark, Action, fee, merge, promotion or commercial change.
