# Private bounded inner equijoin

Independent research continuation of e5c1563bbb503de7f15277d298fcaa45f50cd0cd. Join two constructor-created homogeneous lists on exact same-type scalar paths (int64, bool, string). Preserve left-major/right-minor order, including duplicates. Each output row contains left and right immutable objects in distinct namespaces. No silent truncation. The 65th match is rejected; also enforce individual object and aggregate collection bounds before constructing each row. Existing schema constructor bounds depth and nodes. Charge each key extraction, pair comparison, built output row and result validation row. At 64 by 64 inputs, at most 4096 comparisons and 4352 fuel for 64 matches. Trial object budget commits only on success; consumed fuel is not refunded. No new syntax, runtime integration, public API or MCP exposure. Inner join only; no outer join or index. No measured physical memory or latency gain.

## Actual isolated validation

Go 1.23.2 Linux amd64, GOMAXPROCS=2, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off. 19 Go files, 17 exact predecessor files (git hash-object checked) plus two new files, no stubs. go test -race -count=1 -v ./... PASS (30 tests, 4 new and 26 regression); go vet ./... no diagnostics. 640 concurrent joins, 29 cancellation checkpoints, exact 25 fuel and 111 nodes/490 bytes for 5 results including construction and list debit; 64 matches accepted at 4352 fuel; no-match scan 4224 fuel, 4223 rejected; 65th match and oversized joined row rejected without object debit. 
- native_object_list_join.go 3371f925d10f1a5265d5d5911d65415eedd661b5
- native_object_list_join_test.go c0e6b41707a540807c4e8650b909681ecf23a7d6
- race log SHA256 ea4f25ff2854bfa0882f712872798d52eb6135352adc53ba994d42e1cdd7efb7

Not full engine validation. VM SHA 21db228 remains first in validation queue. No additional PC job now. Before integration approve exact SHA separately under existing WSL2 protections (offline Go 1.23.12, four locks, nonprivileged UID, CPU 150%, RAM 1280 Mio), then go test -race -count=1 -v -run '^TestNativeObject(List|Edit|Replace)' ., go vet ./..., and original 21-step validator. No repeated benchmark, hosted runner, expense, merge, commercial changes.
