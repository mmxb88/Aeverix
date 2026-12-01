# Private bounded homogeneous object collections

Independent research continuation of 23fb821ff001a60b16f76b2a532f71a65d0300f0; does not depend on the pending VM/JSON chain. Adds an immutable homogeneous list of existing constructor-created objects and a literal-path exact scalar equality filter. Input schema is trusted and immutable. Source order and original values are retained; the input slice is copied; no dynamic code or host calls. Bounds: 64 items, 2048 logical nodes including one list container node, 256 KiB logical payload/name bytes per collection. Each occurrence charges its complete tree even when pointers are shared. The existing cumulative budget is reused, with atomic commit on success; a rejected construction/filter returns nil and does not change object counters. Each inspected row charges one fuel unit through a trusted host callback; selected rows incur an additional unit when validating the new collection. Fuel is not refunded. Cancellation is checked at row/phase boundaries. No physical RAM claim. No list syntax, compiler/VM integration, object-list nesting, JSON, MCP or commercial changes.

## Actual isolated validation

Go 1.23.2 linux/amd64, GOMAXPROCS=2, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off. Eleven Go files, nine exact predecessor files (verified against Git tree) plus two new files, no stubs.
- native_object_list.go blob 345f5ca5d7eb68b8f262a21f063a4c56269952cb
- native_object_list_test.go blob 6f83cd7a48624342feabdd4e1cbc318cdfad3db9
- go test -race -count=1 -v ./... PASS: 12 top-level tests (4 new, 8 regression), 11 new rejection cases, 13 cancellation points, 640 concurrent filtering calls. Exact construction: 16 nodes/60 bytes, 3 fuel; two matches: 11 nodes/40 bytes, 5 fuel. Go vet ./... PASS.
- Race log SHA256 64dd591fe61c146db47a9059ae699a887878c2d2095ba4ff44372117179c888c.
No benchmark or full engine validation. Aggregate node limit is implemented but not independently boundary-tested in this isolated suite.

## Deferred integration gate

Do not start a new PC job ahead of VM validation. When approved separately for integration, from experimental/workflow-planner/nativecore with existing WSL2 relay, four locks, Go 1.23.12, nonprivileged UID, network isolation, CPU 150%, RAM 1280 Mio:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObject(List|Edit|Replace)' .
go vet ./...
```
Then original 21-step validator at exact approved SHA. No repeated cache benchmarks, hosted runners, fees, merge or commercial changes.
