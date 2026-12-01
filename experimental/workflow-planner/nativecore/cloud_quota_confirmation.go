package core

// Confirm only observations that could admit optional planning resources.
// Both passes are inside the membership guard; use the most restrictive
// observed CPU count and finite headroom. Never combine unknown memory
// with known headroom. There is no retry, retained state or physical
// resource reservation. This is not an atomic kernel snapshot.
func readConfirmedCloudQuotaResources(root, rel string, cpus int, read func(string) (string, error)) ResourceSample {
	first := readCPUSetResources(root, rel, cpus, read)
	if !first.MemoryKnown || first.Headroom < 2*workerAllowance {
		return first
	}
	second := readCPUSetResources(root, rel, cpus, read)
	if !second.MemoryKnown {
		return ResourceSample{CPUs: 1}
	}
	return ResourceSample{
		CPUs: min(first.CPUs, second.CPUs),
		Headroom: min(first.Headroom, second.Headroom),
		MemoryKnown: true,
	}
}
