# Private host-selected object output

Parent d36edf25113cc3ab5fd94167ed87282196f4addf, corrected object-query candidate (not yet validated on the PC). VM base 21db228 has local evidence 21/21. This adds a private host-selected output name and exact schema, no public object emit, Value, C99, MCP, permission or ABI changes. Reuse the existing binding checker, sorted import and both execution engines; preflight checks the selected top-level binding against the checker environment and requires existing AllowEmit authority even when there are no scalar emits. Caller owns output selection and trusted immutable schema. No new external host access.

After successful execution, verify the runtime object against the selected schema, require remaining fuel >= logical node count, serialize with existing bounded canonical encoder and remaining output bytes (scalar text and JSON share Limits.OutputBytes). Charge one logical fuel unit per node; no additional object construction or object debit for serialization. Errors and cancellation return zero scalar and wire result, including prior emits. A nil output selector preserves the existing private binding path. Neither new source syntax nor public exposure is enabled. Serialization is not a physical allocation guarantee.

## Deferred validation (not executed)

Four tests prepared: exact scalar/JSON shared byte and fuel boundaries, legacy path parity, permission and invalid schema/scope refusals, construction budget, cancellation before/during execution and export, 640 concurrent calls across both engines. Require existing binding, query, JSON, VM and public refusals regressions. No compile, Go test, fuzz, vet or performance result claimed. Validate export c977ccf, import 7e0fe28, corrected bindings 906c970 and corrected queries d36edf2 in order before this candidate. Do not interrupt current CPU/RAM PC validation. Exact SHA approval separately, existing offline WSL2 protections:
```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObject(PrivateOutput|Bindings|Queries|JSON|Bytecode)' .
go vet ./...
```
Then original 21-step validator before integration. No new PC job now, remote tests, GitHub Actions, fees, historical benchmark repeats, merge or commercial changes.
