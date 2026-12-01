# Private typed collection grouping

Independent research continuation of c0c2767e076d1e5a1141698168aeb384a7cfbbf4. Exact scalar key (int64, bool, UTF-8 string) via schema-checked path, first-occurrence order, count and optional integer sum. Output canonical schema has key/count and optional sum. No dynamic code or host access. Sum rejects intermediate signed 64-bit overflow. Empty input retains derived schema and charges one container node. Linear bounded group lookup, at most 2016 key comparisons for 64 distinct keys. Fuel charges source rows, comparisons, output row construction and result validation rows; maximum 2208 units. New objects and result collection are charged using a private trial budget, committed only on complete success. Fuel is not refunded. Cooperative cancellation. No new syntax, engine integration, public API, MCP or commercial changes. No measured physical RAM or latency claim.

## Isolated validation

Go 1.23.2 Linux amd64, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2. Seventeen Go files, fifteen exact predecessor files (their Git blob hashes verified), two new files:
- native_object_list_group.go f00933506d8db72d23165afb0d00a03ece36d7c3
- native_object_list_group_test.go 8f2b7202ebc5c4c29a2214f2d967800480e0746a
- go test -race -count=1 -v ./... PASS: 26 tests (4 new, 22 regression), 640 concurrent group operations, 13 deterministic cancellation checkpoints, six exact-budget rejections, four invalid path cases, two intermediate overflow cases, worst-case 64 distinct keys succeeds at 2208 fuel, rejected at 2207 without object debit. go vet ./... PASS.
- Race log SHA256 7c56059c72a368bee47b76b291f3aa918a2c028809f9f32dd853d37ed323ee1f.

No full repository or engine validation. VM approval remains first. Do not start new PC job now. Before eventual integration, separate exact SHA approval, same isolated WSL2 protections, Go 1.23.12, 150% CPU, 1280 Mio RAM, four locks and offline execution. From experimental/workflow-planner/nativecore: go test -race -count=1 -v -run '^TestNativeObject(List|Edit|Replace)' . ; go vet ./... ; original 21-step validator. No repeated cache benchmark, hosted runner, fee, merge or commercial modification.
