# Alternate cgroup v2 mount discovery

The existing conventional /sys/fs/cgroup fast path is unchanged. If unavailable, a bounded two-pass parser accepts a single alternate full-root cgroup2 mount at a canonical absolute path. It rejects partial roots, multiple cgroup2 candidates, nested/overlapping mountpoints and ambiguous evidence in the synthetic fixtures. Escaped mount paths, cgroup v1, hidden ancestors and mount namespace changes during observation are not supported or guaranteed. No OS resource enforcement or provider-specific detection is added.

## Evidence

Linux amd64, Go 1.23.2, recovered 0.0.29 source with exact experimental adaptive.go, mountinfo.go and mountinfo_test.go baseline blobs. Not a full experimental tree. Seven top-level targeted tests and 25 subtests passed with race detection; go vet passed. Fifteen new synthetic alternate-mount cases; actual alternate mount was not created. Test log SHA-256 78517f37c759ddd2ffa5604af3f5b0661ab6d854c6c52ae50cf306aa294ad9e1.

Five alternating conventional-path microbenchmark trials, GOMAXPROCS=2, 150ms each:

| Round | Before ns/op | After ns/op |
|---|---:|---:|
| 1 | 40332 | 40068 |
| 2 | 33826 | 39234 |
| 3 | 40462 | 44069 |
| 4 | 36636 | 41418 |
| 5 | 40859 | 40826 |
| Median | 40332 | 40826 |

Both medians 4768 B/op and 46 allocs/op. Timing ranges overlap; no improvement claimed. Benchmark log SHA-256 32a517959694d71df2076c45043aac490a8558631bc75c94c24713917d9874e7.

Reproduce: from nativecore, with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off, run go test -race -count=1 -v -run 'Test(AlternateCgroupMount|ConventionalMountTables|AdaptivePolicy|ResourceParsing|AdaptiveResize|FixedLimit|SystemResourceProbe)$' . and go vet ./... . Build baseline and candidate test binaries with go test -c; alternate GOMAXPROCS=2 binaries with -test.run '^$' -test.bench '^BenchmarkSystemResources$' -test.benchmem -test.benchtime=150ms. Full experimental branch validation, cloud execution and peak physical RSS measurement remain pending.
