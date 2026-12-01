# Cloud membership consistency (private research)

Base b21a372541181dae8536816990abbe03f0654428 validated by owner on PC WSL2. Guard visible v2 sampling by reading bounded /proc/self/cgroup before and after the existing quota, headroom and effective CPU-set observation. A changed full membership text or read failure yields one CPU and unknown memory. No retries, additional goroutines, dependencies or cloud API. Stable observations preserve existing semantics. Legacy v1 and desktop unchanged. One extra bounded read on valid v2 path. This detects observed membership changes only; no atomic snapshot, no ABA/remount protection and no claim of same-group quota consistency or physical enforcement.

New targeted test TestCloudMembershipConsistency: nine synthetic subcases, including observed migration, hybrid change, missing/invalid data and stable result. Authored, not executed.

PC only: exact approved SHA, four locks, UID995, Go1.23.12, CPU150%, RAM1280MiB, read-only source, isolated network. From nativecore:

    export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
    go test -race -count=1 -v -timeout=90s -run '^TestCloudMembershipConsistency$' .
    go vet ./...

Then original 21-step validator from checkout root with approved SHA and new evidence directory:

    python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"

Stop at first failure. Archive exact tree, hashes, logs, metrics. No previous SHA replay, benchmark, remote tests, Action, fees, merge, promotion or commercial change.
