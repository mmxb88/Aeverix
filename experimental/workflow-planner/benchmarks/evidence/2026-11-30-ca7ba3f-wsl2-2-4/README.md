# Local MCP cache benchmark: 2 and 4 workers

Exact clean SHA ca7ba3fd3fa014d6d2d990f2ce34385958ed491b. Same executable as the one-worker evidence, SHA-256 050e0ffced68bcc37a270ea4bbdbd3d1fe01fb304cd8e19f6e68df1ee622f450, checked before and after the copy. Debian WSL2 Linux amd64, Go 1.23.12, non-root, private network namespace, four existing relay locks, CPU quota 150%, max RAM 1,280 MiB. No hosted runner.

15 blocks, each a paired comparison of 8 versus 16 cache entries at 2 workers and at 4 workers. Alternating order for both dimensions; fresh process for each of 60 sequential runs; 500 requests × 16 tasks per run. 30,000 verified MCP responses (480,000 task values), identical payload/result hashes across all runs and the prior one-worker reference. Adaptive settings off.

| Workers | Cache | Requests/s incl. startup | First 12 p50 ms | Later p50 ms | Later p95 ms | Later p99 ms | CPU s | Process peak RSS KiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 8 | 419.6 | 2.413 | 1.801 | 3.073 | 3.771 | 0.956 | 11436 |
| 2 | 16 | 437.3 | 2.239 | 1.714 | 2.937 | 3.814 | 0.917 | 11444 |
| 4 | 8 | 413.9 | 2.436 | 1.833 | 3.114 | 3.862 | 1.006 | 11444 |
| 4 | 16 | 429.7 | 2.356 | 1.754 | 3.043 | 3.757 | 0.950 | 11460 |

Each value is the median across 15 runs; tail values are per-run percentiles of the 488 later requests, then the median of runs, not pooled percentiles.

* 2 workers, 16 vs 8: median paired throughput +1.30% (11/15 wins, −7.92% to +11.81%). Paired median P95 −2.30%, P99 −1.28%; one P99 comparison worsened by +207.72%. Separately, median P99 across runs was 3.771 vs 3.814 ms. This does not establish a reproducible tail regression.
* 4 workers, 16 vs 8: median paired throughput +3.84% (13/15, −11.68% to +15.43%). Paired median P95 −3.20%, P99 −1.90%.
* 4 vs 2 workers: median paired throughput −2.40% at cache 8 (3/15 wins) and −0.51% at cache 16 (5/15 wins). The CPU quota is only 1.5 cores; do not generalize to other quotas. No reliable memory gain. Aggregate cgroup peak 84570112 bytes; no OOM or CPU throttling reported.

Decision: keep defaults for now. These are controlled synthetic workloads on the real MCP binary, not production traffic, the full validator or a global performance claim. Do not mix them with the earlier historical commit comparison.

Raw timings, checksums and per-run resource counters: results.json.gz, SHA-256 88a9b7b22a6c18b38d905d16801f38a6a0105f43eabed9661624ae462ab52913. Decompressed JSON SHA-256 fc62878da65d15c4c2349d6c910df64dd86a62e14b9a8bdc3010dba1014993aa. SHA256SUMS.local records the exact local output, including per-process stderr/GC logs and time files preserved on the PC. See the two derived drivers and unchanged timer and matrix; reproducing requires the same approved checkout, prior one-worker reference/binary and local relay. This evidence commit does not change the engine or PR #25.
