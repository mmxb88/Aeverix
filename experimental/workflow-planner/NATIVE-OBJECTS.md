# Internal native object foundation

Baseline 49ba04eab0f4eaba1d2d1de52305928b362efbbc; validated Linux engine reference 490979dc7aeea0a32c08ea8d4b884c7514eaa39c. This is a new internal value representation in nativecore, not yet a language feature. Existing Value JSON, bound input types, parser, bytecode, reference interpreter, workflow records and MCP tools are unchanged.

The constructor owns a sorted private slice of named fields and clones strings after validation. Supports int64, bool, valid UTF-8 string and previously constructed immutable child objects. Mutable arrays/maps, nil and other types are rejected. Field names are ASCII identifiers (1–64 bytes), unique within each object. Initial experimental limits: 16 fields per object, 8 object levels including the root, 256 logical nodes including the root and scalar leaves, and 65536 logical bytes (field names and scalar payloads, not actual heap). Shared children count for each occurrence. These limits are per constructed value, not cumulative per execution; future VM integration must enforce fuel and cumulative allocation budgets separately. No partial value is returned on rejection. Exact path lookup uses binary search without exposing a mutable slice or map.

## Local evidence

The two new Go files were tested unchanged in an isolated dependency-free Go 1.23 module, Linux amd64, Go 1.23.2, AMD EPYC 9V74, GOMAXPROCS=2. Four tests passed under the race detector: typed nested lookup and input slice independence, invalid fields/types, exact depth/node/byte ceilings (including shared-child accounting), and 32 concurrent readers performing 1000 lookups each. Go vet passed.

Five samples of two-segment lookup of an existing scalar from a prebuilt object, 150 ms each, ns/op: 34.22, 34.71, 32.59, 36.37, 34.06. Median 34.22 ns/op. Every sample displayed 0 B/op and 0 allocs/op. Object creation is outside the timed loop. This is a new capability, not a before/after gain, nor evidence of lower peak RSS or full engine speed.

Source Git blobs: 838e48d709c91123339e78b9ec40bff0302cf277 and 2dd256187d3cd6b7533f76f13398678a8ded211e. Test log SHA-256 36354bf2783baedf1db4405843d83d981a7c8837da231f6e66718c9ba2f90338. Benchmark log SHA-256 be0ebbde665017df52f1565d4f4470be899e273c77db49a8ab0465fd00e5aa7b.

## Reproduction

Copy both files to a fresh Go 1.23 module or run in the complete nativecore checkout with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2:

```sh
go test -race -count=1 -v -run '^TestNativeObject'
go vet ./...
go test -run '^$' -bench '^BenchmarkNativeObjectLookup$' -benchmem -benchtime=150ms -count=5
```

Full engine validation of this commit is pending. Terminal DNS resolution for github.com remains unavailable. Next integration work: typed object schema and canonical encoding, cumulative runtime budgets, static checking and syntax, interpreter/bytecode parity, and versioned JSON/MCP support. Do not expose internal objects as host input until these checks are implemented. No commercial release or costs.

## Typed recursive schema foundation

Added private immutable schemas for int, bool, string and nested object fields. Canonical exact structural keys sort field names and encode nested types with unambiguous delimiters, e.g. `{approved:bool;invoice:{amount:int;};}`. These are internal keys, not accepted source syntax. Matching rejects missing, extra or differently typed fields without coercion. The schema constructor preserves the existing 16-field, 8-level and 256-node limits and charges shared schema children for each occurrence. Only constructor-created private values and schemas are supported. No lists inside objects yet. No parser, VM, cache, host input or wire integration in this step.

Tested the two exact previous object files and the two new schema files together in an isolated Go 1.23 module (Go 1.23.2, Linux amd64, AMD EPYC 9V74, GOMAXPROCS=2, offline). Eight tests passed with race detection, including 32,000 concurrent schema checks and 32,000 concurrent object lookups; go vet passed. Canonical order, type differences, invalid schemas, exact recursive matching and resource ceilings tested. Five matching samples on a preconstructed two-level object with two scalar leaves: 22.12, 22.56, 23.00, 23.11, 25.48 ns/op; median 23.00 ns/op, 0 B/op and 0 allocs/op in every sample. Construction excluded. No comparative speedup, full engine or RSS claim.

Exact schema blobs: 671fb38500a60678695e4376b7025c5a29926bf3 and 8a3da4e0fb7493b9027f9ce9a2cb9d32566e43b8. Reproduce using all four native_object*.go files in a fresh Go 1.23 module, or the complete nativecore module:

```sh
GOMAXPROCS=2 GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go test -race -count=1 -v -run '^TestNativeObject'
go vet ./...
GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkNativeObjectSchemaMatch$' -benchmem -benchtime=150ms -count=5
```

Next: bounded cumulative execution accounting and static field-path resolution; then syntax/VM and reference parity. Full validation of the new commits remains pending.
