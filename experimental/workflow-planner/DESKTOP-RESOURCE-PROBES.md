# Desktop resource probes — private experimental groundwork

Base b4795b5d015dc03dcda1f9d9796bb033dfe37df5, adaptive join PC validation reported successful (archive pending when authored). New private Windows and Darwin native readers plus conservative fallback. Existing SystemResources and Linux cgroup handling untouched. No public/MCP/runtime integration yet. Windows GlobalMemoryStatusEx min physical/commit/virtual availability, process affinity and GOMAXPROCS, fail closed if any job object or API failure. Does not infer CPU sets, nested quotas or process policy. macOS SysctlUint32 hw.logicalcpu/hw.pagesize/vm.pages/vm.page_free_count: free pages only, checked sizes, fail closed on absent/denied keys. Host telemetry is not a guaranteed process allowance; desktopConstrainedSample requires independently known remaining ceiling; host must opt in. No new dependencies, subprocess, polling, permissions or platform claims.

References: https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/ns-sysinfoapi-memorystatusex ; https://learn.microsoft.com/windows/win32/api/jobapi/nf-jobapi-isprocessinjob ; https://learn.microsoft.com/en-us/windows/desktop/api/winbase/nf-winbase-getprocessaffinitymask ; https://pkg.go.dev/syscall?GOOS=darwin .

Four targeted tests prepared, not executed: validation, page arithmetic, planner constraints and probe contract. Linux test run checks pure logic/fallback only. Cross-compilation tests build compatibility, not native API behavior. Native Windows/macOS test runs must be separately approved and controlled; no macOS host available assumed.

PC only, exact SHA approval, four locks, UID995, offline, sources RO, CPU150%, RAM1280MiB, Go1.23.12. From nativecore:
```sh
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOWORK=off GOENV=off GOMAXPROCS=2
go test -race -count=1 -v -timeout=90s -run '^TestDesktop' .
go vet ./...
```
With an existing approved writable evidence directory outside the read-only checkout, cross-compile serially, no execution:
```sh
for target in windows/amd64 windows/arm64 darwin/amd64 darwin/arm64; do
  GOOS="${target%/*}" GOARCH="${target#*/}" CGO_ENABLED=0 go test -c -o "$NEW_EVIDENCE_DIR/desktop-${target%/*}-${target#*/}.test" . || exit 1
done
```
Then original validator from checkout root with approved SHA:
```sh
python3 -I experimental/workflow-planner/validate_branch.py --repo "$APPROVED_CHECKOUT" --commit "$APPROVED_SHA" --output "$NEW_EVIDENCE_DIR"
```
Stop first failure, archive logs and binary hashes (not necessarily binary payloads), metrics and exact tree. No Windows or Mac execution inferred from cross-build. No old SHA retest, benchmark, Action, fee, merge, promotion or commercial changes.
