# Private schema-directed JSON import

Research-only branch based on `c977ccf0b80d6d1803c6d46ae6b2001fc98b6c9f`, itself based on the pending VM commit. No changes to PR #25 or the export branch.

Import accepts the experimental typed JSON envelope with exactly two keys per value, arbitrary key/field order, and JSON whitespace. A trusted constructor-created recursive schema determines expected types and field counts. Unknown, missing and duplicate keys, numeric coercion, noncanonical decimal integers, null, wrong types, trailing input, invalid UTF-8 and unpaired surrogate escapes are rejected. A token decoder rejects unexpected composite values without recursively decoding arbitrary input. No JSON data is evaluated as source code.

The wire input ceiling is 256 KiB. Existing schema depth/field/node bounds, prechecked cumulative node availability, and incremental logical byte allowance bound temporary construction. The caller owns the budget exclusively; imports charge the entire validated root once, not each child construction separately. Failed imports do not modify either counter and return nil. Cancellation is cooperative at token/phase boundaries; the bounded Unicode prescan is not preemptible. The final reservation is the success linearization point. No host bindings, public Value changes, runtime fuel integration, public wire contract or MCP exposure yet. No physical memory or performance claim.

## Deferred local validation

Validate the original VM SHA first, then the export SHA independently, then approve this candidate SHA. Never bypass existing local locks or replace an active validation. With approved clean checkout, Go 1.23.12, Debian WSL2, 150% CPU, 1280 Mio RAM, isolated network and nonprivileged runner, from experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectJSONImport' .
go test -run '^$' -fuzz '^FuzzNativeObjectJSONImport$' -fuzztime=10s -parallel=2 .
go vet ./...
```

Expected: five targeted tests, exact nested round trip, Unicode and canonical decimal rejection, atomic cumulative accounting, deterministic cancellation and 32 concurrent readers with 640 successes and 640 budget rejections, fuzz PASS, vet PASS. Then the original 21-step validator at this exact SHA. Preserve raw logs, hashes, resource counters and exact toolchain. No repeated cache benchmarks, hosted runners, fees, merge or commercial changes. Code authored; tests not executed here.
