set -euo pipefail
umask 077
R=/var/lib/aevrix-pc-ca7ba3fd3fa0
B=/var/lib/aevrix-pc-d95a176ebcac
O=$R/work/mcp-caps-2-4
test "$(id -u)" = 995
c=/sys/fs/cgroup$(awk -F: '$1=="0"{print $3}' /proc/self/cgroup)
test "$(cat "$c/cpu.max")" = '150000 100000'
test "$(cat "$c/memory.max")" = 1342177280
export PATH="$B/tools/go/bin:$B/tools/bin:/usr/bin:/bin" HOME="$R/work/home" TMPDIR="$R/work/tmp" GOCACHE="$R/work/cache"
export LC_ALL=C GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOENV=off GOWORK=off CGO_ENABLED=0 PYTHONDONTWRITEBYTECODE=1 GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=off
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="$R/checkout"
sha=$(git -C "$R/checkout" rev-parse HEAD)
test "$sha" = ca7ba3fd3fa014d6d2d990f2ce34385958ed491b
test -z "$(git -C "$R/checkout" status --porcelain --untracked-files=all)"
mkdir -m700 "$O"
cd "$R/checkout/experimental/workflow-planner/corebridge"
{ date -u +%FT%TZ; printf 'SHA=%s\n' "$sha"; go version; uname -sr; cat "$c/cpu.max" "$c/memory.max"; sha256sum "$R/mcp-caps-2-4.py" "$R/mcp-caps-2-4.sh" "$R/mcp-time.py" "$B/matrix.py"; } > "$O/preflight.txt"
b="$R/work/mcp-caps-8-16-r2/mcp"
printf '050e0ffced68bcc37a270ea4bbdbd3d1fe01fb304cd8e19f6e68df1ee622f450  %s\n' "$b" | sha256sum -c
cp "$b" "$O/mcp"
printf '050e0ffced68bcc37a270ea4bbdbd3d1fe01fb304cd8e19f6e68df1ee622f450  %s\n' "$O/mcp" | sha256sum -c
for n in 8 16; do
 printf '#!/bin/sh\nexec "%s/mcp" --bound-cache-entries=%s "$@"\n' "$O" "$n" > "$O/mcp-$n"
 chmod 700 "$O/mcp-$n"
done
echo AEV_MCP_BENCH_STARTED
python3 -I "$R/mcp-caps-2-4.py" "$O"
cat "$c/cpu.stat" "$c/memory.events" > "$O/cgroup.txt"
cat "$c/memory.peak" > "$O/cgroup-peak.txt"
(cd "$O" && sha256sum mcp mcp-8 mcp-16 *.json *.txt *.stderr *.time > SHA256SUMS)
