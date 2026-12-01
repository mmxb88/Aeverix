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

## Cumulative object accounting and static paths

Baseline 32d61e2fb96d6705b15d3580edf7796be3041874. Add private per-execution accounting infrastructure with configurable ceilings up to 4096 logical nodes and 1 MiB of logical payload and field-name bytes. Existing per-object ceilings remain unchanged. Every constructed or imported tree occurrence consumes its full logical cost, including aliased children; no refunds. Construction validates in a bounded temporary array and reserves the cumulative budget before copying owned field names, strings and retained fields. Invalid input or a denied reservation does not decrement either counter. The unmetered constructor remains private for existing internal tests; future execution integration must use the metered builder and charge imports. This does not yet enforce limits in the VM, nor does it replace fuel or measure physical heap. Static schema resolution returns exact scalar type or child schema for a sequence of literal field names and rejects missing properties, non-object traversal, wildcard and invalid paths.

Local isolated validation used the exact prior object/schema source and test files, with only native_object.go modified and three new files. Go 1.23.2, Linux amd64, AMD EPYC 9V74, GOMAXPROCS=2, offline. All 12 tests passed with race detection, including four new tests for cumulative cost, atomic rejection, imports/limit rejection and static paths; go vet passed. Five 150ms samples for resolution of two literal path segments on an existing schema: 35.10, 35.90, 35.94, 34.98, 36.12 ns/op (median 35.90). All displayed 0 B/op and 0 allocs/op. No before/after speedup claimed. Test log SHA-256 493ea968889a5333199073385f7f599c20f1c28d72010d0b326d3bf81a7aa487; benchmark log SHA-256 e1703d40d2b81b78f085b079342e6f32c63bec89921fbf0f47679f93f7d625c2.

Exact tested blobs: native_object.go d88d1351a00beb9ff813831bf8874db28cbf1131; native_object_budget.go 1255233f1fee19be43b04c2cc72a7c5a611803a3; native_object_path.go 369f221fca14a7d3f784b324c4a7def918130037; native_object_budget_test.go 0a36be1ce9981db6df92ca6c7e84759e2d86d92c.

Reproduce with all seven native_object*.go files in an isolated Go 1.23 module or the complete nativecore module:
```sh
GOMAXPROCS=2 GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go test -race -count=1 -v -run '^TestNativeObject'
go vet ./...
GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkNativeObjectStaticPath$' -benchmem -benchtime=150ms -count=5
```

Next: source syntax and checker integration, then metered reference/bytecode execution and versioned host/JSON/MCP integration. Full engine verification is still pending for these new internal components. No public or commercial changes.

## Standalone object schema grammar

Baseline fb138f3145cf1520bb41268c907cf83ffc6c241f. Add private parseNativeObjectSchema, a recursive descent reader for the existing canonical structural schema format. Example: `{invoice:{amount:int;currency:string;};approved:bool;}`. The parser accepts ASCII space, tab, CR and LF between tokens, mandatory semicolons and exact primitive type names. It rejects comments, trailing input, duplicates, malformed identifiers and unsupported types. The source is capped at 65536 bytes, each identifier at 64 bytes, each object at 16 fields, depth at 8 and global logical nodes at 256. Depth and node limits are checked during parsing, not only after construction. Returns no partial schema on failure. Successful schemas are immutable and canonicalized by the existing constructor, independent of source field order. This is standalone type-declaration syntax; object expressions and declarations are not yet accepted by the main program parser, static checker, VM or MCP.

### Local evidence

Go 1.23.2, Linux amd64, AMD EPYC 9V74, GOMAXPROCS=2, offline. The isolated module contains the three exact existing native_object.go, native_object_budget.go, native_object_schema.go blobs (d88d1351a00beb9ff813831bf8874db28cbf1131, 1255233f1fee19be43b04c2cc72a7c5a611803a3, 671fb38500a60678695e4376b7025c5a29926bf3), and the two new files. Three unit tests plus five fuzz seed subtests passed with the race detector, including canonical round trips, exact typed matching with an actual constructed nested object, 23 malformed declarations and boundary checks for all five limits. Go vet passed. A separate non-race fuzz run, 3 seconds, two workers, executed 126452 inputs and found 48 new interesting inputs (53 total including seeds), with no failure. This is limited-duration fuzzing, not a security certification.

Exact tested new blobs 0160d36c3555685df1c11661e3e7c76761337dcf and f305a725c030b116635474405004d30fd190ed91. Local test and fuzz log SHA-256 f7d7d560c32a82bfe0d785ca932439a506ad9933f0569595d5cda8edc51f5247 and af754c8da9f9de4f06c0c0233494fbfc9a03c792d600ccebec9fbeb62dce95e0.

Reproduce in nativecore or a fresh Go 1.23 module with the five files above:
```sh
GOMAXPROCS=2 GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local go test -race -count=1 -v -run '^(TestNativeObjectSchemaParse|FuzzNativeObjectSchemaParse)'
go vet ./...
GOMAXPROCS=2 GOPROXY=off go test -run '^$' -fuzz '^FuzzNativeObjectSchemaParse$' -fuzztime=3s -parallel=2
```

The full nativecore module and full validator remain unexecuted locally; github.com DNS remains unavailable. No performance comparison or physical RSS gain claimed. Next: experimental object expression syntax and checker/VM integration with cumulative fuel and object accounting. No public or commercial changes.
