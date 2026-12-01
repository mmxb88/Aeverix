# Private object collection search and integer reduction

Independent research continuation of 13e5d4219abecee3e200fe8eafa6bd08b9ef069d, separate from the pending VM/JSON integration queue. First matching index (zero-based, -1 absent) with exact scalar type and path; integer sum, minimum and maximum. One fuel unit per inspected row; search stops at first match. Sum rejects signed 64-bit overflow at each intermediate result, even if a later value would bring it back into range. Empty sum returns zero; empty min/max reject. Failure and cooperative cancellation return zero with an error, not a partial answer. No new object allocation or logical object budget debit; no language syntax, engine, public API, MCP or commercial integration. Projection remains future work.

## Isolated validation actually run

Go 1.23.2 linux/amd64, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2.
13 Go files: 11 predecessor files matching the Git blobs reported in the list, edit and replacement evidence plus the following new files:
- native_object_list_reduce.go blob 402951072550c6b443addcd8796cbbca7b89ecb4
- native_object_list_reduce_test.go blob 19600beb0414635843a45499c2f4f6e29f869af4

go test -race -count=1 -v ./... PASS, 16 top-level tests (4 new, 12 regression), go vet ./... PASS. Six fuel-exhaustion cases, two intermediate overflow cases, ten invalid path/type/operation cases, eleven cancellation cases. Exact boundary acceptance at 2048 nodes (23 objects with 89 nodes each plus container), 262144 bytes (4 objects of 65536 bytes), 64 items; one further row in each case rejected without debit. Race log SHA256 0cea615c20ef366acda6a9c1c8ae0e5ad1ab555fb3ba653e631aa337e204bd71. No full engine test or benchmark.

## Deferred integration gate

VM validation remains first. No new PC job requested now. When separately approved, from experimental/workflow-planner/nativecore with existing WSL2 isolated relay, four locks, nonprivileged UID, Go 1.23.12, CPU 150%, RAM 1280 Mio:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObject(List|Edit|Replace)' .
go vet ./...
```
Then original 21-step validator for exact approved candidate. No repeated cache benchmark, hosted runner, fee, merge, commercial or public modification.
