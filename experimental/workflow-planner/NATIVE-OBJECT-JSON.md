# Private bounded JSON export for native objects

Research-only addition on a separate branch based on `21db228b33f6c68b7c08f51c08c07157285d9cbb`. The existing PR #25 head remains fixed for its pending private VM validation. This codec is not an exposed language builtin, public Value extension, JSON import path, MCP tool or versioned public wire contract.

The private encoder accepts only constructor-created immutable values and recursive schemas, requires exact schema matching, serializes sorted field names deterministically, and preserves scalar int64 via decimal strings (consistent with the current structured scalar representation). Example: `{"type":"object","fields":{"n":{"type":"int","int":"9223372036854775807"}}}`. No reflection of host objects or permissive coercions. Output size is measured after escaping and limited to the trusted caller's byte cap (0..256 KiB); temporary string escaping is bounded by the existing per-object payload ceiling. Cancellation is checked at entry, per object/field and before success. No partial payload on failure. The logical read-only encoder does not construct another native object, does not modify execution budgets and is not yet called from either engine. No performance claim.

## Validation (deferred until the VM SHA is validated)

With existing approved relay, nonprivileged WSL2, four locks, Go 1.23.12, CPU 150%, RAM 1280 MiB, exact clean SHA. From experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectJSON' .
go test -run '^$' -fuzz '^FuzzNativeObjectJSON$' -fuzztime=10s -parallel=2 .
go vet ./...
```

Expected 4 targeted tests, deterministic bytes and exact int64 endpoints, exact output cap, escaped-output overflow, schema mismatch, cancellation and 32 concurrent readers with 640 successful and 640 rejected exports, fuzz PASS and vet PASS. Then original full 21-step validator at the exact candidate SHA, only after separate approval. No benchmark repetition. Code authored, not executed here. No hosted runner, fee, commercial change, merge or public exposure.
