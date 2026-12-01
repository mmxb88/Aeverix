# Cloud CPU-set admission (private research)

Base: bf48f5e4288514b5f843e11f1831e794de67d731. Existing v2 CPU quota hierarchy, memory headroom and runtime GOMAXPROCS are retained. SystemResources now also caps the v2 sample by the leaf cpuset.cpus.effective count. The kernel effective set incorporates ancestor CPU-set restrictions; hidden restrictions and per-thread affinity are not inferred. Missing, empty or malformed effective lists fall back to one CPU while retaining independently valid memory evidence. Parsing is bounded to 8192 bytes, validates even after reaching the worker cap, rejects overlapping/unsorted ranges and avoids expansion. v1, desktop probes, public core, commercial and MCP interfaces unchanged. This is advisory scheduling, not enforcement. Snapshot races, CPU hotplug and actual cloud environments remain unverified.

New tests authored, not executed: TestCloudCPUSetCount and TestCloudCPUSetResources. PC only, exact approved SHA, four locks, UID 995, Go 1.23.12, CPU 150%, memory 1280 MiB, source read-only, isolated network. From nativecore:

    export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
    go test -race -count=1 -v -timeout=90s -run '^TestCloudCPUSet' .
    go vet ./...

Then from the checkout root run the original validator:

    python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"

Stop at first failure, record hashes/logs/metrics and exact tree. No benchmark, remote execution, Action, fee, merge, promotion or commercial change. No separate replay of prior candidate. Synthetic cases do not certify actual cloud deployment.
