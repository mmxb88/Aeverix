# Prepared native input decoding without a duplicate schema map

Baseline e20dc26d02144900192163da4f61b50015320ddc, native_inputs.go blob 8ce4779d264ca3c8ffff3d4949a1310f47fbcba3. Prepared execution compares input names and types against the immutable prepared schema during decoding. It no longer allocates a second schema map or iterates that map after decoding. Unprepared execution retains its schema construction. Schema mismatch is reported after ordinary validation, preserving error precedence for malformed values and budget failures. Exact schema cardinality and type matching remain enforced; no change to authorization, fuel, output limits or list/byte accounting. No pooling or unsafe operations.

## Measured local isolated decoder evidence

Go 1.23.2 linux/amd64, AMD EPYC 9V74, GOMAXPROCS=2. A temporary module reconstructed the actual decoding functions (baseline and candidate), Value and Limits types, boundName, boundInt, boundValue, executionErr and relevant constants from the branch source. JSON tags were omitted from the isolated Value and Limits types; no JSON serialization, compiler or VM was involved. TestPreparedDecodeParity passed with race detection; go vet passed. The test makes 60 comparisons (prepared and unprepared paths, input counts 0–16, wrong names/types, invalid and canceled contexts, invalid limits, malformed integers, byte/list budgets and mixed types).

BenchmarkPreparedDecode uses repeated calls on already constructed input/schema maps, with 1, 4 or 16 integer inputs (9007199254740993), checking successful output map length. Five samples per variant and field count, 100ms per sample, same binary, not alternating. 30 measured samples:

| Inputs | Baseline median ns/op | Candidate median ns/op | Baseline median B/op | Candidate median B/op | Baseline allocs/op | Candidate allocs/op |
|---:|---:|---:|---:|---:|---:|---:|
|1|418.6|237.9|680|344|5|3|
|4|764.8|563.6|704|368|8|6|
|16|3429|2242|2545|1336|20|18|

Raw latency samples (baseline -> candidate, ns/op):
- 1: 420.2, 423.0, 386.7, 418.6, 407.2 -> 231.1, 240.9, 250.8, 235.1, 237.9
- 4: 763.3, 776.4, 756.0, 863.3, 764.8 -> 551.3, 572.2, 563.6, 553.7, 569.5
- 16: 3565, 3429, 3403, 3538, 3428 -> 2240, 2219, 2242, 2383, 2263

16-input baseline bytes varied between 2544 and 2545; all other displayed allocation metrics were stable across samples. Benchmark log SHA-256 f248908b0c874c3e221e3254182bbeefc1dc589ad9f615b51809d53dd987e046. No significance test. These are isolated decoder metrics, not full engine or peak RSS evidence.

## Reproduction and limitations

In nativecore run GOMAXPROCS=2 GOPROXY=off GOSUMDB=off go test -race -count=1 -run '^TestPreparedDecodeParity$'; go vet ./...; go test -run '^$' -bench '^BenchmarkPreparedDecode$' -benchmem -benchtime=100ms -count=5. The test includes the original decoder and schema comparison to permit same-binary comparison. The new TestPreparedProgramSchemaMismatchNoPartial integration regression has been added but not executed: no full checkout is accessible from the terminal (github.com DNS failure). Full native/MCP and physical RSS validation remain pending. No release acceptance or commercial changes.
