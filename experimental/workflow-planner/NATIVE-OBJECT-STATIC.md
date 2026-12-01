# Private static checking of nested object expressions

Baseline: `fdde2de8837ccf829c0d4a6182ac264f5a6c696e` (private parser validated on Debian WSL2). Adds a private checker entry point, shared static traversal, and tests. No public type syntax, compilation, runtime, MCP, C99, WASM, cache/default or commercial change.

```
let order = {invoice: {amount: 42, currency: "CAD"}, approved: true};
let total = order.invoice.amount * 2;
assert order.approved;
emit total;
```

Object literals infer exact structural schemas using the existing bounded constructor, not a second schema implementation. Canonical recursive keys are independent of field order. Each selector uses the existing schema resolver and returns the exact scalar type or child schema. Local bindings and choose branches preserve structural types. Both branches and every function body are statically checked by the shared traversal. No object parameter/return declarations, object equality, direct object output, list fields, dynamic property access, coercion or object host inputs in this stage. Existing scalar functions can consume scalar properties. The maximum 16 fields, 8 object levels and 256 logical nodes also apply to inferred schemas composed via aliases, not just syntactic literals. Values and cumulative runtime allocations/fuel are not checked by this stage. Type checking does not execute any expression. Public Check still compiles only the legacy syntax and never allocates the private schema map.

## Local validation pending

Exact clean approved SHA, existing WSL2 relay locks, nonprivileged isolated job, Go 1.23.12 and existing CPU/RAM limits. From experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectStatic' .
go test -run '^$' -fuzz '^FuzzNativeObjectStatic$' -fuzztime=10s -parallel=2 .
go vet ./...
```

Expected: four top-level tests including 18 rejection cases, fuzz PASS (no partial result/noncanonical schema/panic), vet PASS, then original 21-step full validator on the exact new SHA. Retain logs, hashes, exit statuses and resource counters. No repeat of completed cache benchmark campaigns. No hosted runner, fee, merge or commercial change. Tests authored; no execution claim until evidence. Next: private metered interpreter for object construction and access, then bytecode parity.
