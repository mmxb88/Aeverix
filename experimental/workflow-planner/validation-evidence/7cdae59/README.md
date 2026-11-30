# Independent AEVRIX PR #25 validation — 2026-11-30

Experimental branch measured: `7cdae59dc8c160820de676ceeffbb5daf01eabd6`.
The previous confirmed checkpoint `047ce775e515738b15510166d69fc52420f6bb42`
is its ancestor, eight commits back. GitHub objects were reconstructed into
exact clean detached shallow checkouts: 2,585 and 2,566 tracked files,
respectively; each entire tree and blob set verified with Git. This is not a
full-history clone. No source ref, PR merge, deployment or commercial work
was changed.

## Unmodified experimental head

- Original Linux validator: 21/21 stages, 247 experimental archive files
  hashed to the original Git blobs, 474 Go tests/subtests under the race
  detector, Go Vet on three modules, C99 and MCP smoke tests.
- Official MCP Python SDK 1.29.0: four tools enumerated, 64-bit integer
  retained, unauthorized emission rejected without a partial response.
- Nested object internals: 0 B/op and 0 allocations in all three repetitions
  of static path, schema match and lookup; medians 44.66, 24.90 and 55.54 ns/op
  on this host. These helpers are not language syntax or MCP features yet.

## Reproducible process measurements

Linux amd64, Go 1.23.12, two pinned logical CPUs (0,1), one workflow worker,
GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=off. Alternating baseline/candidate order;
fresh MCP process per run, same workloads and byte-identical validated
outputs. GNU time peak RSS is per process, not aggregate cgroup memory.
CPU is median user+system within each run. Times below are medians.

| Comparison | Pairs × requests per process | Peak RSS KiB | CPU s | Elapsed ms |
| --- | --- | --- | --- | --- |
| `047ce77` → `7cdae59`, warm | 9 × 4,000 | 9,188 → 9,164 | 1.82 → 1.87 | 1,819.30 → 1,845.81 |
| `7cdae59` → schema ownership candidate, warm | 7 × 4,000 | 9,124 → 9,128 | 1.79 → 1.76 | 1,783.41 → 1,758.00 |
| `7cdae59` → candidate, unique source every request | 7 × 1,000 | 9,100 → 9,084 | 0.97 → 0.97 | 942.33 → 911.79 |

RSS moved both directions in every comparison (lower in 6/9, 5/7 and 4/7).
The process results do not establish any reduction in peak RSS or sustained
CPU/wall-time improvement. No token or cloud cost claim.

## Candidate: remove a redundant cold-miss schema copy

A cold typed-cache miss already owns a fresh schema. Transfer that map to
the immutable prepared program instead of cloning it a second time.
Public preparation still copies the caller's map, permission/syntax checks
are unchanged, and checker work uses its own mutable scope. An ownership
regression test mutates the caller's map after preparation for both paths.
Candidate passed 398 native and 60 bridge Go test/subtest events with race
detection and both Go Vet runs; official MCP SDK probe also passed.

- Cold 16 bindings, 7 alternating pairs: 10,216 → 9,055 B/op (-11.36%),
  95 → 94 allocations/op, median latency 14,944 → 13,727 ns/op.
- Cold one binding: 6,417 B/op and 63 allocations/op both.
- Warm 16 bindings: still 0 B/op and 0 allocations/op. An isolated six-pair
  repeat measured 2,233 → 2,298.5 ns/op for a repeated key and
  2,338 → 2,432.5 ns/op for alternating keys, with 5/6 slower in both.
  Keep this candidate in review; no promotion based on the cold result alone.

## Real profiling and next target

The existing profiling script ran on the exact original binary, not a
synthetic Go fixture. Of allocated bytes in these instrumented workloads,
typed `RunWave` accounts for 38.08% flat and typed `ExecuteTyped` 27.07%;
record `ExecuteRecords` accounts for 35.62%, `RunWave` 19.62% and
`RunWave.func1` 19.39%. Profiles are not RSS or latency benchmarks.
Target retained bridge results and wave allocation next rather than relying
on a cold-cache microbenchmark for whole-process RAM.

Linux was executed. Cross-compilation, if present in the evidence, is not
a runtime result; Azure, AWS and Google Cloud were not exercised. No
version publication, Stripe/Render change or paid runner.

## Repeat

1. Check out both immutable Git commits from the private repo. Run
   `python3 experimental/workflow-planner/validate_branch.py --repo . --commit <exact SHA> --output <new directory outside repo>`.
2. Build `./cmd/aevrix-workflow-mcp` from each tree's
   `experimental/workflow-planner/corebridge` using
   `CGO_ENABLED=0 GOTOOLCHAIN=local GOPROXY=off go build -trimpath -buildvcs=false`.
   Run `benchmark_process.py` with the two binary paths, `--count 4000`,
   `--rounds 9` (or 7 for the candidate), and a fresh `--output` path.
   Pin the same two available CPUs with taskset.
3. For the candidate alone, run `benchmark_churn.py --probe <path to benchmark_process.py> --before <base binary> --after <candidate binary> --count 1000 --rounds 7 --output <new JSON>`.
4. For cold cache measurements, use the identical
   `bound_cache_ownership_test.go` harness on both trees with
   `go test -run '^$' -bench '^BenchmarkBoundCache(OwnedSchemaMiss|SchemaHits)$' -benchmem -benchtime=250ms`, alternating order per pair.
5. With official Python MCP SDK 1.29.0 installed, run the supplied
   `sdk_probe.py` against each binary. The raw profiles are not published;
   the exact reports can be regenerated with upstream `profile_engine.py`.

Cross-builds finished for Windows amd64, macOS amd64/arm64 and Linux arm64:
eight binaries (native CLI and MCP bridge for each target), type and
SHA-256 in `cross-builds.txt`. None were run on those platforms.
