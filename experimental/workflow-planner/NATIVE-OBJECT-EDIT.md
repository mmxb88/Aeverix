# Private immutable field addition and removal

Independent research continuation of 2ff7c9e0c6d8269500391afdfa8f994ea27aa5f8, not on the unvalidated VM/JSON/binding/query chain. The helper adds a previously absent field or removes an existing field at an exact path. Each ancestor's value and canonical schema are rebuilt together; original objects and unchanged children remain immutable. Removal does not refund resources. Addition requires an exact declared schema field and matching constructor-created value. No implicit parent creation or overwrite, no dynamic code evaluation, and no public API. A private trial budget charges each newly constructed tree and is committed only after full success. Schema construction is bounded by existing per-tree limits; schema metadata allocation is not included in the logical value counters. Cancellation is cooperative. Caller exclusively owns the budget.

## Actual isolated validation

Go 1.23.2 Linux amd64, GOMAXPROCS=2, GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off. The isolated nine-file module contains the seven exact predecessor files from NATIVE-OBJECT-REPLACEMENT.md plus two new files. No stubs.
- native_object_edit.go blob e9d8c84defd213b864655324fa26cf7610193704
- native_object_edit_test.go blob d2a138c8064a99afe58abcfc5a9d5669550703eb
- go test -race -count=1 -v ./... PASS: eight top-level tests, four new and four replacement tests; 12 new rejection cases; four new deterministic cancellation points; 640 concurrent add/remove cycles (1280 successful transformations). Exact nested add cost 9 nodes/33 bytes; inverse removal 7 nodes/29 bytes; deleting the last field costs 1 node/0 bytes. Go vet ./... PASS.
- Race log SHA256 9ef3093cced6858782b734c6828825b217c3bebc95a7e3a94e16115ca88e4841.
No full engine or performance validation. No change to existing candidate queue.

## Deferred integration gate

Before eventual integration, approve the exact candidate SHA separately with the existing Debian WSL2 isolated relay, four locks, nonprivileged account, Go 1.23.12, CPU 150%, RAM 1280 Mio. From experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObject(Edit|Replace)' .
go vet ./...
```

Then original 21-step validator at approved SHA. Do not start this job ahead of pending VM validation. No repeated cache benchmarks, hosted runner, fees, merge, commercial or MCP modifications.
