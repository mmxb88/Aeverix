# Cloud quota confirmation (private experimental)

Base d90a8149c451d5908415c2e0c35be387c4705131, owner-reported WSL2 validation successful. Keep the membership guard around both observations. When initial known headroom reaches 64 MiB (the existing minimum planning allowance), sample the same visible v2 hierarchy once more. Combine minimum CPU count and minimum headroom; if the second memory evidence is unknown return one CPU and unknown RAM. Lower/unknown initial headroom does not trigger confirmation. Existing cpuset fallback, v1, desktop and commercial surfaces unchanged. No new dependencies, network calls, polling or retries. This may nearly double metric reads on eligible observations; no performance improvement claimed. No atomicity, ABA, remount, real cloud or hard-limit guarantee. The prior membership fixture now expects 18 metric reads rather than 9; its nine scenarios and membership checks are retained.

PC-only protocol: exact approved SHA, four locks, UID995, Go1.23.12, CPU150%, RAM1280MiB, source RO, isolated network. From nativecore:

    export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
    go test -race -count=1 -v -timeout=90s -run '^TestCloudQuotaConfirmation' .
    go vet ./...

Then original validator from checkout root:

    python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"

Two new test functions (14 table subcases and one unknown case), not executed. Stop on first failure, archive exact tree, logs, SHA256, resource metrics. No benchmark, remote execution, Actions, fees, merge, promotion, commercial changes or separate old-SHA replay.
