package core

import "fmt"

// Private advisory targets. These are not memory reservations, physical limits,
// or an instruction-budget policy. A host must separately apply the worker
// ceiling, existing cache-pressure recovery rules, and optional scratch gate.
// Do not expose these targets as portable program semantics.
type coordinatedResourceTargets struct {
	workers      int
	cacheEntries int
	allowScratch bool
}

// planCoordinatedResources uses one trusted observation and gives dispatch
// priority over cache growth and optional scratch work. The active count is
// the number of currently running workers, which can exceed the new dispatch
// target while draining. Never assume that reducing a limit frees memory.
// No mutation, sampling, retained state, background work or public exposure.
func planCoordinatedResources(s ResourceSample, workerCeiling, cacheCeiling, active int) (coordinatedResourceTargets, error) {
	if workerCeiling < 1 || workerCeiling > MaxSchedulerWorkers ||
		cacheCeiling < 0 || cacheCeiling > MaxCacheEntries ||
		active < 0 || active > MaxSchedulerWorkers {
		return coordinatedResourceTargets{}, fmt.Errorf("invalid coordinated resource configuration")
	}
	p := coordinatedResourceTargets{workers: min(workerCeiling, AdaptiveWorkers(s))}
	if s.CPUs < 1 || !s.MemoryKnown || active > p.workers {
		return p, nil
	}
	// Preserve the existing base and per-worker planning allowances. The
	// current observation may already account for live memory; intentionally
	// do not credit it back or infer memory released by cache eviction.
	required := uint64(max(active, p.workers)+1) * workerAllowance
	if s.Headroom < required {
		return p, nil
	}
	remaining := s.Headroom - required

	// Optional cache tiers reserve 32 MiB for up to four entries and 64 MiB
	// for larger configured capacities. These are experimental margins,
	// not estimates of actual cache heap size.
	if cacheCeiling > 4 && remaining >= 2*workerAllowance {
		p.cacheEntries = cacheCeiling
		remaining -= 2*workerAllowance
	} else if cacheCeiling > 0 && remaining >= workerAllowance {
		p.cacheEntries = min(cacheCeiling, 4)
		remaining -= workerAllowance
	}
	// Optional scratch consumes a distinct planning margin. No new margin
	// is allocated from the portion already assigned to cache or workers.
	p.allowScratch = remaining >= workerAllowance
	return p, nil
}
