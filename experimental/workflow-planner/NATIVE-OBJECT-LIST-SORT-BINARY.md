# Experimental stable binary insertion sort

Independent branch from c0c2767e076d1e5a1141698168aeb384a7cfbbf4, the projection and reference-sort candidate, without depending on any unvalidated indexed/adaptive algorithms. Retains the existing reference unchanged. The private alternative checks the last key first (already ordered fast path), then finds the stable upper bound by binary search and shifts a contiguous bounded range with copy. Preserves first-occurrence ordering of equal keys, both directions, exact int64/string semantics, original row identities, logical result costs and atomic object debit. Cancellation checked on key reads/comparisons and result validation. Fuel is not refunded, and the comparison-dependent fuel contract differs from the reference. No new retained index, but no claim of fewer physical allocations until measured. Movement cost remains quadratic in the worst case; bounded at 64 rows.

## Independent algorithm model check (executed in JavaScript, not Go)

Exhaustively enumerated every sequence of length 0..7 over three integer keys and both sort directions (6560 cases). Compared row identity order against sort by key and original index; all matched. Also counted 64 reverse/sorted/equal cases and duplicate-key examples. Derived maximum comparisons sum(i=1..63)(1+ceil(log2(i))) = 378. Reverse64: 378 comparisons plus 128 key reads/result validations = 506 fuel, versus reference 2016 comparisons and 2144 fuel. Ordered64/equal64: 63 comparisons and 191 fuel, equal to reference. This model is not compilation or validation of the Go source.

## Deferred Go validation — not executed

Four tests prepared: 800 seeded differential cases across int64/string and both directions; exact fuel boundaries for 64 rows; 509 deterministic cancellation points, budget failures, invalid paths/types; 640 concurrent calls. New optional benchmark across sorted, reverse, random and duplicate-key regimes, reference versus binary. No test, vet or benchmark execution claimed. No CPU/RAM improvement claim. Reference remains default. VM 21db228 still first in existing validation queue. No additional PC job requested until separate exact-SHA approval and queue resolution.

From experimental/workflow-planner/nativecore using existing protected WSL2 relay:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectBinarySort' .
go vet ./...
go test -run '^$' -bench '^BenchmarkNativeObjectBinarySort64$' -benchmem -count=5 .
```
Then original 21-step validator at approved SHA before integration. New benchmark after correctness only. No historical cache benchmark repeated, hosted runner, expense, merge, public or commercial change.
