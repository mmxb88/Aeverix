# Private immutable object replacement

Independent research branch based on the last validated interpreter SHA cb14720a6e2197ef4877e06d5b97500c0d4d55b6, not on any unvalidated VM/JSON/binding/query candidate. No changes to PR #25. A private helper replaces an existing path with a value of exactly the schema's existing type. It rebuilds ancestors only and retains unchanged child references. Per-object size and cumulative limits apply to every rebuilt ancestor. A private trial budget is committed only on complete success; failures and cooperative cancellation leave both caller counters unchanged. The caller owns its budget exclusively. No creation/deletion of fields, schema mutation, language builtin, compiler or VM integration, MCP or public changes in this stage. No claim of memory or speed improvement.

## Isolated test evidence

Linux amd64, Go 1.23.2. Seven exact Go files in an isolated module; five dependency blobs from the validated baseline checked against its Git tree:
- native_object.go d88d1351a00beb9ff813831bf8874db28cbf1131
- native_object_budget.go 1255233f1fee19be43b04c2cc72a7c5a611803a3
- native_object_schema.go 671fb38500a60678695e4376b7025c5a29926bf3
- native_object_path.go 369f221fca14a7d3f784b324c4a7def918130037
- cancellation.go 1cbadf24d72997e56ef5ac081d4c028ca64bb346

New source blob 5988e07a0984f78f584ee407e67a97b226d2d471; test blob cd687df4554eba4597b92130ed6fbe64c1bf506f.
With GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2, go test -race -count=1 -v ./... PASS (4 tests, 9 rejection cases, 4 deterministic cancellation points, 640 concurrent replacements); go vet ./... PASS. Exact charge for nested replacement 7 nodes/29 bytes; same-schema direct child replacement 5 nodes/20 bytes. Test log SHA256 9810b63a6becf5db1f855a0be0078ba9a59251cd5ea5a5561cdf1853a42b63eb. No dependency stubs. This is an isolated seven-file result, not full repository validation.

## Deferred full validation

Keep the VM validation queue unchanged. Do not start another PC job now. Before eventual integration, separately approve this exact candidate and run from experimental/workflow-planner/nativecore with the existing isolated WSL2 protections: go test -race -count=1 -v -run '^TestNativeObjectReplace' . ; go vet ./... ; original 21-step validator at the approved SHA. No repeated cache benchmarks, hosted runner, fees, merge or commercial changes.
