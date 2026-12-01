# Bounded mount-table compatibility

The resource sampler previously used the same 8 KiB limit for /proc/self/mountinfo and individual cgroup metrics, conservatively disabling adaptation on larger mount tables. The candidate retains the small-file fast path and scans larger tables with a 1 MiB total limit and a 64 KiB scanner token cap. It rejects ambiguous conventional mountpoints, unsupported roots, malformed entries and incomplete scans. Metric-file limits and worker policy are unchanged. No cgroup v1 or hidden ancestor support.

## Local evidence

Linux amd64, Go 1.23.2. Recovered 0.0.29 source plus the exact experimental adaptive.go baseline (blob 60e1232889f9fea06a21a46decc0caeb202883b6); not the full experimental branch. Six targeted top-level tests and ten subtests passed, including oversized synthetic mount tables, error paths, existing adaptive scheduler and real local resource probe. Go vet passed on this reconstruction. Test log SHA-256 17dd08cd57b93e16b0b5b5987367b4821366f0cf177e474b8bd964637b632510.

Five alternating trials of BenchmarkSystemResources, GOMAXPROCS=2, 150ms per trial, with the exact experimental benchmark source. Ordinary visible mount table (about 1.2 KiB). Raw ns/op:

| Round | Before | After |
|---|---:|---:|
| 1 | 38897 | 35448 |
| 2 | 47339 | 40771 |
| 3 | 47563 | 46404 |
| 4 | 39009 | 45208 |
| 5 | 40407 | 38207 |
| Median | 40407 | 40771 |

Median 4768 B/op and 46 allocs/op for both. Timing ranges overlap; no demonstrated speed improvement. No peak RSS measurement. An initial streaming-on-all-files prototype increased allocations and was discarded. Benchmark log SHA-256 1d302331c097dcd20e806b262913d728ba676e0afdfc3b586ca392bedbfbab67.

Reproduce on the same pinned baseline and candidate trees using offline Go, `go test -race -count=1 -v -run 'Test(ConventionalMountTables|AdaptivePolicy|ResourceParsing|AdaptiveResize|FixedLimit|SystemResourceProbe)$' .`, `go vet ./...`, and alternating binaries from `go test -c` with `GOMAXPROCS=2 ./core.test -test.run '^$' -test.bench '^BenchmarkSystemResources$' -test.benchmem -test.benchtime=150ms`.

No Azure/AWS/GCP execution, no verified cloud savings, no full experimental regression or commercial release.
