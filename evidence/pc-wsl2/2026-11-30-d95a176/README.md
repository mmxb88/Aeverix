# AEVRIX PC validation — 2026-11-30

Executed on the owner's Intel Core i7-6700HQ Windows 10 PC in Debian WSL2. No hosted runner, external SDK session, shared cloud host, or network during the tests. Go 1.23.12; identical sandbox limits across compared revisions: 150% of one logical CPU and 1280 MiB. The worker setting is independent of that CPU quota.

- Candidate: `d95a176ebcac48b93fe50670ab1bff8290a5fe00`
- Reference A: `047ce775e515738b15510166d69fc52420f6bb42`
- Reference B: `7cdae59dc8c160820de676ceeffbb5daf01eabd6`
- Original branch validator: **21/21 stages**. Go race-test pass events: 19 planner, 404 nativecore, 66 corebridge, **489** total including subtests. Three Go Vet checks, three binary builds, three C99 checks and three MCP checks passed. 265 archived source files verified against Git objects.
- Functional fuzzing: `FuzzNativeObjectSchemaParse` for **65 seconds**, 434,370 executions with one worker, PASS.
- Original Go profile tool: typed and record cache probes collected CPU and heap allocation profiles. These explain where CPU and allocations go, not process physical memory.
- Original process benchmark: five paired and alternated trials of 500 requests per binary. Median peak RSS (KiB): A→candidate 8,804→8,812; B→candidate 8,856→8,796. **No consistent process RSS reduction is demonstrated.**
- Independent stdio matrix: 162 alternated trials (ABC/BCA/CAB), **15,552** requests. Tested 1/2/4 workers, 2/8/16 tasks, cache on and off; verified returned typed and record values for all trials. Example, 4 workers / 16 tasks / cache on: median per-trial P95 after the initial 12 requests was A 3.9155 ms, B 3.5969 ms, candidate 3.3131 ms. This is one synthetic workload, with Go GC tracing enabled, not a universal speedup.
- MCP cross-builds succeeded for Linux ARM64, macOS Intel and ARM64, and Windows AMD64. They are **compilation-only**, not native execution evidence.
- Not covered here: independent official external client/SDK smoke, native Windows execution, controlled cgroup pressure tests, and execution on other OSes or cloud providers. The matrix cgroup value is an aggregate sample including the harness and page cache, not engine RSS.

## Evidence and reproduction

`AEVRIX-PC-Evidence.zip` SHA-256: `279d75e43d61820538aa21ad7aa3fee1b6be56a8dfb5de3b77da36d20ac02623`. The 382 entries include `SHA256SUMS`, source SHA-256s, redacted raw logs, JSON samples, benchmark outputs, Go profile summaries, and the supplement/matrix scripts. No executable or private credential is included.

1. Check out the three exact SHAs in separate clean Git worktrees on the same PC. Build with the same Go version and no external Go module fetch.
2. Run `python3 -I experimental/workflow-planner/validate_branch.py --repo <checkout> --commit <candidate-sha> --output <new-evidence-dir>` under Linux with Go, GCC, Clang and GNU time available.
3. Review the logged commands and the included harnesses to repeat the same comparisons, pinning CPU, memory and GC settings. The profile command is `python3 -I experimental/workflow-planner/profile_engine.py --repo <candidate-checkout> --commit <candidate-sha> --output <new-profile-dir>`.
4. In an extracted evidence directory, run `sha256sum -c SHA256SUMS`. The summary distinguishes sanitized logs from original-process hashes. Do not combine the single-worker and traced matrix measurements as one sample.
