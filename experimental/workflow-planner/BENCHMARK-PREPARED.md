# Prepared workflow benchmark

Baseline commit: d042b16f5ef8bd78799ad0a5de66091e9e446e67. Exact baseline nativecore tree 0a6bb5fab66b2f2e57d08928384ee541f5f9cad9 and corebridge tree 03323388175c8874970100cffaec397c88c53348 were independently reconstructed from local files and matched GitHub. The only benchmark harness addition to baseline was the identical workflow_bench_test.go. Candidate nativecore tree 205ac652e6b6a62a20022e8fe49b48588833786b and corebridge tree 72836ab606eb703056006f53dff31426144210be. Both use Go 1.23.2 Linux amd64, AMD EPYC 9V74; GOMAXPROCS=2, cgroup cpu.max 400000 100000 and memory.max 4294967296. Offline GOPROXY=off GOSUMDB=off GOTOOLCHAIN=local. No network/LLM/SDK or MCP serialization involved. Both benchmarks run the whole workflow API including graph, preflight, native execution, allocations, structured results. Record workload is the three-stage invoice test; typed workload has four tasks including parallel reductions and final assertion. Both use the same host policy before/after.

Reproduce by using separate baseline/candidate checkouts, copying only corebridge/workflow_bench_test.go from candidate to baseline, and alternating baseline then candidate five times from each corebridge directory:

```sh
GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkWorkflow' -benchmem -benchtime=200ms -count=1
```

Actual samples in order (ns/op, B/op, allocs/op):

| Trial | Records before | Records after | Typed before | Typed after |
|---|---|---|---|---|
| 1 | 137937,105176,1021 | 74988,49135,500 | 117984,81465,811 | 84442,39327,400 |
| 2 | 124171,105174,1021 | 72784,49134,500 | 90641,81464,811 | 68396,39326,400 |
| 3 | 114984,105173,1021 | 65014,49134,500 | 97748,81462,811 | 63327,39328,400 |
| 4 | 112285,105178,1021 | 72458,49137,500 | 92565,81469,811 | 64890,39324,400 |
| 5 | 133454,105177,1021 | 65179,49133,500 | 85427,81467,811 | 62752,39325,400 |
| Median | 124171,105176,1021 | 72458,49134,500 | 92565,81465,811 | 64890,39326,400 |

Log SHA-256 before 9985e84c733b94ebf8b5ae52cdc10e136120774df696a54698ecc76a89c0aa2e; after 9ada5a8ff526709f51feffc304dba6838b7e9378c273d7990547039e8b4c6a53. Raw numerical samples above, not full logs. Median comparisons are descriptive, not statistical significance claims. Shared hardware, short microbenchmarks, two synthetic representative programs; B/op measures cumulative allocation per workflow, not live or peak heap/RSS. No claim about production costs, energy or token savings.
