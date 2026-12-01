package core

const cloudMembershipPath = "/proc/self/cgroup"

// Check membership on both sides of the visible v2 metrics read. If the
// process migrated, old-group headroom must not authorize optional resources.
// Compare complete bounded membership text, including hybrid entries.
// This is not an atomic snapshot: ABA migration, remounts and unobserved metric changes
// inside the same group remain possible. Never retry in a sampling loop.
func readStableCloudResources(root string, cpus int, read func(string) (string, error)) ResourceSample {
	fallback := ResourceSample{CPUs: 1}
	before, err := read(cloudMembershipPath)
	if err != nil || len(before) > 8192 {
		return fallback
	}
	rel := unifiedMembership(before)
	if rel == "" {
		return fallback
	}
	s := readConfirmedCloudQuotaResources(root, rel, cpus, read)
	// An unknown memory observation cannot admit optional resources.
	// Still check membership, since callers also consume the CPU sample.
	after, err := read(cloudMembershipPath)
	if err != nil || before != after {
		return fallback
	}
	return s
}
