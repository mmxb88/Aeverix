# Reconstruction 0.0.4 — local validation

New reconstruction, not original code. Go 1.23.2 on Linux amd64. Source archive Aeverix-reconstruction-0.0.4-source.zip: 18 files, 21460 bytes, CRC checked, SHA-256 f5713a5a4d15e11679a9dcff2f1730debd6e0d0b0bc0d8b23f585c2019b8069b, Git blob 7ea8495730a939f14baf4f6b0c1ae49a7ea16c70. Archive supplied separately; upload not confirmed.

Checked native signed 64-bit arithmetic in VM, independent big.Int oracle remains in reference interpreter. 121644 arithmetic comparisons passed (12 operators times 121 boundary pairs, 10000 seeded random pairs and 16 mixed-type pairs). Existing 48 historical cases, generated comparisons and concurrent VM reuse tests passed. New exact-source LRU per MCP session: 16 entries, 128 KiB retained source, 32768 retained instructions. Oversized programs bypass retention, invalid source/budget not cached. Fresh budget/state per run; cache concurrency tested with 640 successes and 640 deliberate budget failures. Four MCP test functions passed; go test -race -count=1 -v ./..., go vet ./..., CLI and actual MCP subprocess verified (720, budget refusal, 720). Logical limits only, not hard process CPU/RAM isolation.

Fresh 0.0.3 baseline vs final 0.0.4, same environment, factorial 12, three 100 ms benchmark runs; medians:

| Mode | 0.0.3 ns/op | 0.0.4 ns/op |
|---|---:|---:|
| Reference parse+execute | 10871 | 11273 |
| Bytecode compile+execute | 14609 | 13925 |
| Bytecode precompiled reuse | 6550 | 5560 |
| Cached bytecode | N/A | 5699 |

Reuse 115 -> 70 allocs/op, 9098 -> 8298 B/op. Short microbenchmark, not general performance proof. No original engine comparison. Reference default remains. Native WASM/C99/OpenCL, hard resource isolation, installers and commercial service still incomplete. No workflows or deployments.
