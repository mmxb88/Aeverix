# Independent Linux validation of PR #25

Candidate: `490979dc7aeea0a32c08ea8d4b884c7514eaa39c`; Git tree `6bd2a04090ff4e498d03907d4ddcdd514d98db59`.
Baseline for the last three optimizations: `584fbeb49d03a39661b3b40777d7273b790fc21e` (three intervening commits: warm typed-cache keys, canonical integer decoding and prepared-schema decoding). This is not a comparison against released Core or the entire PR's ancestry.

## Source and checks

Private ordinary HTTPS clone could not authenticate in the isolated terminal. Reconstructed the complete committed snapshot from the authorized GitHub connector's recursive tree and blob objects. Verified byte length/object IDs, restored binary blobs via Base64, reproduced the exact original commit and trees and checked out the commit. `git fsck --full --no-reflogs` passed; the checkout was clean with 2,575 tracked files. Ancestors were not downloaded. The validator independently verified all 237 files in its experimental source scope.

The unmodified `experimental/workflow-planner/validate_branch.py` passed all 21 steps on Linux amd64, Go 1.23.12, GCC 14.2.0, Clang 19.1.7 with verified UBSan runtime, GNU time. The first run failed at C99 linking because the test environment lacked the Clang UBSan archive; the exact source was rerun unchanged after installing the verified runtime locally. Pass events including subtests: planner 19, nativecore 383, corebridge 60, each with race detection. Vet passed for all three modules, three binaries built, three C99 smoke groups and three workflow MCP stdio smoke groups passed. This is a Linux experimental validation, not a security certification or release approval.

Official Python MCP SDK 1.29.0 negotiated 2025-11-25, discovered the four tools, verified lossless 64-bit typed data flow, and observed fail-closed behavior with no partial result when permission was absent. See `sdk_probe.py` and `official-sdk.json`. Windows amd64, macOS amd64/arm64 and Linux arm64 targets cross-built for native CLI and workflow MCP, but were not executed on those hosts. No provider-specific Azure, AWS, or Google Cloud runtime claim.

## Paired performance

Same Linux amd64 cloud executor (Intel Xeon Platinum 8573C), Go 1.23.12, identical toolchain and flags, no other scheduled tests during measurement. Benchmark script uses 7 paired rounds, 4,000 calls per executable per round (56,000 MCP calls total), one workflow worker, two Go scheduler threads, a warm bound cache across 12 programs, and alternating execution order. The exact stdout digest matched across all 14 runs. Its wall measurement includes process startup and full stdio workload.

| MCP process metric, median | Before | After |
| --- | ---: | ---: |
| Peak RSS, KiB | 9,060 | 9,124 |
| User + system CPU, s | 1.62 | 1.65 |
| Wall, ms | 1,587.895 | 1,594.309 |

Ranges overlap and paired changes are mixed. These runs do not demonstrate a process-level gain or establish a meaningful regression. No comparison of cloud cost, PSS or fleet capacity.

Existing end-to-end host-engine cached benchmark, six alternating runs per revision, 200 ms per subbenchmark, excluding stdio and JSON:
 
| Warm execution | Before | After |
| --- | ---: | ---: |
| Typed latency, ns/op | 6,108.5 | 5,762.0 |
| Typed bytes/op; allocs/op | 5,480; 53 | 5,064; 48 |
| Record latency, ns/op | 6,984.0 | 7,658.5 |
| Record bytes/op; allocs/op | 7,488; 67 | 7,080; 62 |

The byte and allocation savings persist on these full-engine workloads. The record latency increase is an observation in the sampled benchmark, to be confirmed separately, not a root cause or general regression. No engine source modified.

## Reproduce

1. In an authorized private clone with both commits, prepare a separate worktree per SHA. Verify both commit IDs; use Go 1.23.12 and the same host/toolchain for both. Keep evidence outside the worktrees.
2. Run the candidate's unmodified validator with `python3 experimental/workflow-planner/validate_branch.py --repo . --commit 490979dc7aeea0a32c08ea8d4b884c7514eaa39c --output /tmp/aevrix-validation-evidence`. GNU time must be available as `/usr/bin/time`; GCC and Clang with UBSan must be in PATH.
3. From `experimental/workflow-planner/corebridge` of each worktree, with `GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOENV=off GOWORK=off CGO_ENABLED=0 GOMAXPROCS=2`, run `go build -buildvcs=false -trimpath -o /tmp/before-mcp ./cmd/aevrix-workflow-mcp` (or `/tmp/after-mcp`). Invoke the candidate's `benchmark_process.py /tmp/before-mcp /tmp/after-mcp --count 4000 --rounds 7 --output /tmp/aevrix-process.json`.
4. Build each test binary with `go test -buildvcs=false -trimpath -c -o /tmp/before-test .` (or `/tmp/after-test`). Run both in alternating order six times with `GOMAXPROCS=2 /tmp/before-test -test.run '^$' -test.bench '^BenchmarkWorkflowBoundCache/(typed|record)_cached$' -test.benchmem -test.benchtime=200ms`.
5. From a trusted Python MCP SDK 1.29.0 environment run `python3 sdk_probe.py /tmp/after-mcp`. For cross-builds set `GOOS`, `GOARCH`, `CGO_ENABLED=0` and build `./cmd/aevrix` in nativecore and `./cmd/aevrix-workflow-mcp` in corebridge.

### Additional native checks

All 18 distinct supplemental programs passed on Linux: native CLI, diagnostics, strict native MCP, Python SDK and structured SDK, Node/WASI, adaptation, structured/trace/cancellation/permission/limits, Linux isolation modes, direct WASM and C99, broader C99, offline npm/MCP package and publication preflight. C99 reported 821 comparisons, 204 strict sanitized builds and 107 source cases. Package checks were local: nothing was published or deployed. See supplemental-native.json for the exit codes and hashes.

### Record latency recheck

Eight additional paired repetitions targeted only the full-engine cached record workload, 500 ms per trial, same binaries, alternating run order, GOMAXPROCS=2 and a fixed two-logical-CPU affinity (0,1). Median was 7,622.5 → 7,426.5 ns/op with highly overlapping ranges (7,459–13,379 before; 6,871–15,346 after). The slower record median from the first pass did not reproduce. No performance correction is justified by these measurements. Raw paired samples: record-latency-recheck.json.

Reproduce by wrapping the previous record-only test command in `taskset --cpu-list 0,1` on a host where those logical CPUs are available and using `-test.benchtime=500ms`, alternating variant order for eight pairs.
