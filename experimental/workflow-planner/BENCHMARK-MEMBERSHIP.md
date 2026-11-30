# CPU metric and unified membership parsing

Baseline: 4f77a1b9f4ef0900ae6d1af7ae71f8614e898884. The experimental reader now parses the CPU quota without allocating a slice, preserving whitespace semantics, and requires a unique canonical unified cgroup v2 membership. Duplicate, malformed unified entries and selected unsupported path characters are rejected. Legacy entries are ignored, not used for cgroup v1 resource detection. Existing mount and resource policy unchanged.

## Evidence

Linux amd64, Go 1.23.2, recovered 0.0.29 core with exact experimental sampler and mount files. 288 test/subtest pass events, four tested packages passed, three packages without tests; race detection and go vet passed. Two new test functions, 17 membership subtests and 11 CPU parsing fixtures. Real local resource probe reported four CPUs and known finite memory headroom. No full experimental branch regression or actual cgroup v1 test.

Five alternating trials on the same local mount, GOMAXPROCS=2, 200ms per trial.

| Round | Before ns/op | After ns/op | Before B/op | After B/op |
|---|---:|---:|---:|---:|
| 1 | 49636 | 40388 | 2528 | 2480 |
| 2 | 46313 | 51162 | 2528 | 2481 |
| 3 | 44627 | 51226 | 2528 | 2480 |
| 4 | 47008 | 47710 | 2528 | 2480 |
| 5 | 45399 | 45843 | 2528 | 2480 |
| Median | 46313 | 47710 | 2528 | 2480 |

32 to 30 allocs/op in every trial; median bytes reduced 1.90%, allocation count 6.25%. Median latency increased 3.02%; overlapping ranges, no speedup claimed. No peak physical RAM, token, cost or cloud saving established.

Log SHA-256: test JSONL 93d25a330082aff2ccc69b36ec00df15ecc1058bb544b35a4a8143d7e3220d11; benchmark 6a89b6245bd6ee8e6bb5217bffada0dc4037cc1d5b0a071dacf5349069f0e7c9.

Reproduce with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off, go test -race -count=1 -json ./..., go vet ./..., and alternating go test -c binaries using GOMAXPROCS=2, -test.run '^$', -test.bench '^BenchmarkSystemResources$', -test.benchmem, -test.benchtime=200ms. Full experimental tree, cloud and RSS validation remain pending. No commercial or public release.
