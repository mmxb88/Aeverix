package core

import (
	"path/filepath"
	"strconv"
	"strings"
)

// CPU IDs in the kernel's effective list are decimal, sorted and disjoint.
// Count only up to the scheduler maximum but validate the entire bounded input.
// Never expand ranges into per-CPU storage.
func effectiveCPUSetCount(raw string) (int, bool) {
	if len(raw) == 0 || len(raw) > 8192 {
		return 0, false
	}
	var previous uint64
	count := uint64(0)
	first := true
	for {
		part, rest, more := strings.Cut(raw, ",")
		loText, hiText, ranged := strings.Cut(part, "-")
		lo, ok := cpuSetID(loText)
		if !ok {
			return 0, false
		}
		hi := lo
		if ranged {
			hi, ok = cpuSetID(hiText)
			if !ok || hi < lo {
				return 0, false
			}
		}
		if !first && lo <= previous {
			return 0, false
		}
		first = false
		previous = hi
		count = min(uint64(MaxSchedulerWorkers), count+hi-lo+1)
		if !more {
			return int(count), true
		}
		raw = rest
	}
}

func cpuSetID(raw string) (uint64, bool) {
	if len(raw) == 0 || len(raw) > 10 {
		return 0, false
	}
	for i := 0; i < len(raw); i++ {
		if raw[i] < '0' || raw[i] > '9' {
			return 0, false
		}
	}
	n, err := strconv.ParseUint(raw, 10, 32)
	return n, err == nil
}

// The effective leaf set already reflects visible ancestor cpuset restrictions.
// It is advisory, not a reservation or per-thread affinity measurement.
// Preserve independently observed memory limits; missing or invalid CPU-set
// evidence can only reduce parallelism to one. Legacy v1 remains unchanged.
func readCPUSetResources(root, rel string, cpus int, read func(string) (string, error)) ResourceSample {
	s := readResources(root, rel, cpus, read)
	if s.CPUs <= 1 {
		return s
	}
	raw, err := read(filepath.Join(root, rel, "cpuset.cpus.effective"))
	if err != nil {
		s.CPUs = 1
		return s
	}
	n, ok := effectiveCPUSetCount(raw)
	if !ok {
		s.CPUs = 1
		return s
	}
	s.CPUs = min(s.CPUs, n)
	return s
}
