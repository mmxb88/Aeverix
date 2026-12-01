# Lower-allocation conventional mountinfo parsing

Baseline: 3e81ea848779ed6011fb6186e3138f65d4d30815. The conventional cgroup v2 mount parser now retains only the relevant space-delimited kernel fields and a four-field tail, avoiding the strings.Fields slice allocation per mount line. Kernel whitespace in paths is escaped. Nested mountpoints under /sys/fs/cgroup are conservatively rejected, including before the root entry or in the streaming fallback. Alternate mount discovery and resource policy remain unchanged. This is not a general parser for arbitrary mountinfo-like text.

## Local measurements

Go 1.23.2 linux/amd64, reconstructed 0.0.29 with exact baseline adaptive.go, mountinfo.go, alternate_mount.go, mountinfo_test.go, alternate_mount_test.go, adaptive_test.go and existing resource benchmark. The complete experimental tree was not available. Same local mount table, five alternating trials, GOMAXPROCS=2, 200ms each.

| Round | Before ns/op | After ns/op |
|---|---:|---:|
| 1 | 39331 | 44626 |
| 2 | 47279 | 45799 |
| 3 | 39779 | 40632 |
| 4 | 41542 | 43843 |
| 5 | 42083 | 36171 |
| Median | 41542 | 43843 |

Every baseline sample: 4768 B/op, 46 allocs/op. Every candidate sample: 2528 B/op, 32 allocs/op. Reductions 46.98% and 30.43% respectively. Median latency increased 5.54%, with overlapping ranges; no speed gain is claimed. These are allocation totals, not peak RSS, CPU consumption, or cloud cost.

37 targeted test/subtest passes (7 top-level, 30 subtests), five new cases, race detector and go vet passed. Three new nested-mount regression cases fail with the old parser and pass with the candidate. All available reconstructed Go suites: 269 test/subtest pass events (76 top-level), four tested packages passed, three packages without tests. Real local SystemResources probe returned a known sample with four workers; nested fixtures are synthetic. No actual alternate or nested mount was created.

Logs SHA-256:
- targeted: de8d27161972464b52ea742afedcae9d7ffcada0e9f89829c0283af5d24d703c
- baseline negative control: c6e75ba5b7f0a480168ec3e5779b8a49014fafe7304d247dec76370015ad90f4
- reconstructed regression JSONL: ec7261010305e2c6cfc9b771ba33cd517e4d8b66cb120b95378d0aebd9d22a35
- benchmark: 6decf4da11d2a9b8fde83845377938eeba233fcb019a9f05c10f9fa1fdc6a04b

Reproduce from nativecore with GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off: go test -race -count=1 -json ./...; go vet ./...; go test -c -o core.test .; alternate baseline/candidate GOMAXPROCS=2 ./core.test -test.run '^$' -test.bench '^BenchmarkSystemResources$' -test.benchmem -test.benchtime=200ms. Full experimental branch, cloud and physical memory measurements remain pending.
