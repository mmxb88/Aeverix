# Experimental indexed object grouping

Independent branch based on 62e3b31c607aa3658f56033f69938ddd075f650d, the isolated-tested nested-loop join baseline, not the unvalidated indexed join candidate. Reference grouping is unchanged. Private hash index of at most 64 scalar keys preserves first-occurrence order without map iteration. Existing immutable result schema, count/sum, intermediate int64 overflow checks, object limits and atomic budget are retained. Separate fuel model 2N+2G on success (N input rows, G output groups); 64 distinct keys accept 256 rather than 2208 units. No automatic dispatch. Hash costs depend on key size and Go implementation; fuel is not a CPU measurement.

## Executed isolated validation

21 exact Go files (19 predecessor files plus 2 new), no stubs, Linux amd64 Go 1.23.2, GOMAXPROCS=2, GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local GOWORK=off GOENV=off. go test -race -count=1 -v ./... PASS: 34 tests (4 new, 30 regression), 900 differential count/sum comparisons, 640 concurrent groupings, 14 cancellation checkpoints, two overflow rejections, six exact-budget rejections. go vet ./... PASS.
New blobs: c086f9690503047bf3266bc704f768e7c2367ef7 and add8e173f98cf559a6fe459184eb8e14eceb201c.
Race log SHA256 dcbb068f8c5f51d696b128c10d152a0ef3fc28790cf65fbe1ad93e96c3575d27.

## New focused microbenchmark

AMD EPYC 9V74, isolated ChatGPT Linux environment, not user's WSL2 PC. Command: go test -run '^$' -bench '^BenchmarkNativeObjectIndexedGroup$' -benchmem -benchtime=150ms -count=5. 40 observations, integer keys, sum enabled, medians of five samples per variant. Sequential Go benchmark, not paired randomized trials. Includes full output construction. No previous cache benchmark repeated.

| Rows / distinct keys | Reference ns/op | Indexed ns/op | Time change | Reference B/op | Indexed B/op | Allocations ref/indexed |
|---|---:|---:|---:|---:|---:|---:|
| 4 / 1 | 1107 | 1249 | +12.83% | 800 | 800 | 22/22 |
| 4 / 4 | 1780 | 1948 | +9.44% | 1296 | 1296 | 37/37 |
| 64 / 1 | 4665 | 5733 | +22.89% | 800 | 4920 | 22/24 |
| 64 / 64 | 40075 | 21125 | -47.29% | 11136 | 15256 | 337/339 |

Individual timing samples (ns/op, execution order):
- 4/1 reference 1107,1085,1111,1097,1158; indexed 1310,1213,1249,1283,1242.
- 4/4 reference 1759,1772,1780,1977,1856; indexed 1889,1899,1948,1983,2171.
- 64/1 reference 4665,4949,4517,4848,4404; indexed 5666,5582,5854,5733,5790.
- 64/64 reference 40075,37958,41953,40980,39273; indexed 21125,20196,21219,21064,21831.
Original benchmark log SHA256 49e63055f3b736261bf339d5d244c21772b6e61fb71eb0df235441d6b4866b01. Hashes identify local logs, not uploaded raw log files. B/op is allocation volume, not peak RSS. Indexed grouping is faster in the 64-distinct case only, and allocates 4120 additional bytes there. Small and low-cardinality workloads regress. Keep reference default; investigate bounded lazy/adaptive indexing and verify actual CPU/RAM before integration. No production performance claim.

## Deferred integration gate

VM 21db228 still pending, keep existing PC queue. No new PC job now; approve exact SHA separately before full validation with existing WSL2 protections, then go test -race -count=1 -v -run '^TestNativeObjectIndexedGroup' ., go vet ./..., original 21-step validator. No hosted runner, fees, merge, commercial or public change.
