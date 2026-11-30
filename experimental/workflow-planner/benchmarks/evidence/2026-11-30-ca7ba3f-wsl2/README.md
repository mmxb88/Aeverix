# Paired local MCP cache-capacity benchmark

Tested clean commit `ca7ba3fd3fa014d6d2d990f2ce34385958ed491b` on Debian WSL2, Go 1.23.12, Linux amd64. WSL2 cgroup CPU quota 150%, memory cap 1,280 MiB; non-root job, network namespace isolated, four existing local CI locks; no hosted runner.

One locally built MCP executable (SHA-256 `050e0ffced68bcc37a270ea4bbdbd3d1fe01fb304cd8e19f6e68df1ee622f450`), one worker, 16 tasks per request, fixed Go runtime settings, adaptive settings off. 15 alternating pairs of 500 MCP stdio calls per capacity, 15,000 calls. Every typed and structured output was checked. Workload and canonical result hashes matched in all 30 runs. Both alternatives restart the process for each run. The first 12 callbacks are reported separately; subsequent callbacks are not assumed all cache hits.

| Median of runs | 8 slots | 16 slots |
|---|---:|---:|
| Requests/s incl. startup | 426.4 | 444.9 |
| First 12 calls p50, ms | 2.286 | 2.189 |
| Later calls p50, ms | 1.750 | 1.665 |
| Later calls p95, ms | 3.137 | 3.023 |
| Later calls p99, ms | 3.937 | 4.028 |
| MCP process peak RSS, KiB | 11484 | 11460 |
| CPU user + system per run, s | 0.935 | 0.885 |

Paired throughput change (16÷8−1): median +4.40%; range −17.22% to +18.07%; 12/15 pairs favored 16. Highest measured process RSS 11600 and 11752 KiB respectively; no repeatable reduction in RSS is demonstrated. The aggregate job cgroup peak was 44380160 bytes (includes harness and build activity), no OOM. End-of-run CPU throttle counter was 1. This is a defined synthetic workload run through the real MCP binary, not production traffic and not a full regression suite. No global default or SLO change is implied.

- `results.json.gz` contains every raw request latency, checksums, process and sampled cgroup measurements. Gzip SHA-256 `d10070a5111ba3b790b535b226ab2c7653304818ebc5382b1c50da0dcd182daf`; decompressed JSON SHA-256 `1cbb4db55e34a6fec912c3d23c8b7becd54f5ed984f88293ea9c4f44f819eec5`.
- `preflight.txt` gives the checked commit and execution details. `cgroup.txt` is the final aggregate snapshot.
- Read `mcp-caps.sh` for the build/runtime and reproducing the experiment with an approved local relay. Paths are historical; recreate the same directory layout or change paths without changing runtime/limits/workload. The first attempt stopped before any calls because `/usr/bin/time` was an empty non-executable file. The successful run pointed the otherwise identical local matrix driver at a `getrusage(RUSAGE_CHILDREN)` wrapper, without changing the system. Use the same wrapper for both capacities.
