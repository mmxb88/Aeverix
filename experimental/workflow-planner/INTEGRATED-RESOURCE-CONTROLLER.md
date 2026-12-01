# Integrated resource controller — private candidate

Base 00243560e12ba179f46902ce791d3be47d27d396, validated PC 21/21, public boundary fixed. Import the seven nativecore cache implementation/test files byte-for-byte from validated cbbd2d23aa7c94ef9a374f8b0527aead6ad17024, and the two pure planner files from 507c878aa3f3b014e7e18301d3bd5e1dd23e895c. The earlier independent controller is replaced by a new private integration (not a default runtime change); its recovery semantics are retained. A dedicated fixed scheduler and dedicated BoundCache are attached to one shared retention owner under scheduler.mu. Start 1 worker/0 cache. Observe monotonic host sample IDs, immediately reduce, require three fresh equal targets for growth. Apply the fixed plain-cache weight (0..16 sixteenths, floor, remainder to bound cache). No borrowing, no workload-prediction claim. Global retained quotas are 16 entries, 128 KiB source/key bytes, 32768 instructions maximum; actual heap/RSS and independent bound executions are not globally limited. Scratch flag remains advisory; no collection algorithm selected from host resources. Public setters reject conflicting ceiling mutations for attached scheduler/cache. Close drains admitted work at one-worker ceiling, clears both caches immediately and prevents in-flight insertion retention. The closed controller observes terminal zero optional capacity. No public API added, no MCP/production wiring, no sampler goroutine, no change to validated object-language files.

Lock order controller -> scheduler -> plain cache -> bound cache. Workers release cache locks before scheduler accounting; never acquire compileMu during resize/close. Dedicated host must avoid inverse locking. Tests gate cold compileMu, not retention mutex. No claim of proven deadlock freedom or measured performance.

## New validation — not executed

Five new root tests cover: recovery/deduplication/tiers/retained handles and setter refusal; four-worker drain, 32 admissions and queued cancellation; Close with in-flight compilation; 17 configured splits and exclusive attachment; 512 concurrent operations (64 observations, 448 executions). Original component test files imported unchanged. Existing prior checks are not repeated at their old SHAs; full validator at new SHA is integration regression, not a rerun of historical benchmarks. PC only, four locks, exact SHA separately approved, UID995, read-only source, offline, Go1.23.12, CPU150%, RAM1280MiB.

```sh
cd experimental/workflow-planner/nativecore
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestIntegratedResources' .
go vet ./...
```
Then original 21-step validator from approved checkout root:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop on first failure. Archive exact SHA, tree, logs, exit codes, cgroup CPU/RAM/OOM/swap and archive hashes. No remote tests, Actions, fees, merge, promotion or commercial changes. No code executed here.
