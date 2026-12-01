# Private object read-only queries

Research-only child of `6b81c9b8186eb0d169ef3ae529379fc918455025` on a separate branch. PR #25 remains at the pending VM candidate. Four private query functions: object_field_count (direct field count), object_node_count (logical tree nodes), object_logical_bytes (logical payload/name bytes, not RSS), object_has (exact direct field presence, case-sensitive; malformed names rejected). Empty objects have zero fields, one node and zero bytes. No dynamic retrieval of arbitrary values, mutation, new retained objects, external calls, or public API changes. Counts and bytes use constructor metadata; membership is bounded by existing name/field limits. Existing reference and VM call/argument ticks cover the operations. Legacy local functions with the same names take precedence, including forward references; names are not globally reserved. The old builtin table and old opcode numbers are unchanged. Static checking requires object arguments and a string for membership. New opcode only executes with private budget. No throughput or RAM claim.

## Deferred validation

Validate the VM, JSON export, import and binding predecessors at their exact previously approved SHAs first. Then separately approve this candidate, with existing WSL2 locks, offline Go 1.23.12, CPU 150%, RAM 1280 Mio, nonprivileged UID and network isolation. From experimental/workflow-planner/nativecore:

```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -run '^TestNativeObjectQueries' .
go vet ./...
```

Expected: four tests, 30 fuel-sweep comparisons, exact 27 ticks for constructed object queries and 15 ticks for imported queries, correct direct/recursive counts, zero new object charges, malformed field and type rejection, no partial output, legacy local function precedence and public rejection. Then full original 21-step validator at exact candidate SHA. Preserve raw logs, hashes, counters. Tests authored, not executed. No hosted runners, costs, cache benchmarks, merge or commercial modifications.
