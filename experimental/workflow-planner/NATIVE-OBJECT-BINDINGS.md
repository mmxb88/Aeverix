# Private object host bindings

Research-only child of `7e0fe28a091c5668f4d58e4d659da7d2da8a1e2d`, separate from PR #25 and earlier candidates. Trusted host passes immutable constructor-created schema and typed JSON data for each input_ binding. Source is parsed and checked independently, recursively registering all schema children. Inputs are visible only in main-program scope, not implicit function captures. Existing authorization policy is checked before importing. No data is substituted into source. Only object bindings supported in this private entry point.

Input count <=16, total wire bytes including binding names <=256 KiB, one fuel unit per binding, existing cumulative node/byte limits shared by imports and all later construction. Full imported tree charged once per input; references do not construct new values. Sorted binding names make import error order deterministic. Fresh environment/budget each run; no partially returned result on any failure. The same import path feeds reference or bytecode engines, no public API, cache, MCP or commercial changes. Host must not mutate the map concurrently; schemas are immutable. No claim of physical memory or throughput improvement.

## Deferred validation

First validate VM, export and import predecessors with their original protocols and exact approvals. Then approve this candidate separately. From experimental/workflow-planner/nativecore, using existing WSL2 relay, four locks, isolated network, nonprivileged UID, Go 1.23.12, CPU 150%, RAM 1280 Mio:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectBindings' .
go vet ./...
```

Expected: four targeted tests; exact output/fuel/budget parity, nested input schema resolution, no data-to-code substitution, failure atomicity, static scope and permission rejection, cancellation and 64 concurrent successful calls. Then original full 21-step validator on exact new SHA. Record raw logs, hashes, counters. No benchmark repetition, hosted runner, fees, merge or commercial changes. Tests authored, not executed here.
