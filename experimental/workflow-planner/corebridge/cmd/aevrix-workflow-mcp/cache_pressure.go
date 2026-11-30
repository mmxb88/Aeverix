package main

import (
	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// cachePressure is owned by a serial MCP session. Thresholds are heuristic
// headroom observations, not a memory reservation. Unknown evidence disables
// retention. Recovery requires three consecutive favorable observations.
// There is no timer, background goroutine or forced garbage collection.
type cachePressure struct {
	ceiling, current, pending, streak int
}

func (c *cachePressure) observe(s core.ResourceSample) int {
	target := 0
	if s.MemoryKnown && s.Headroom >= 64<<20 {
		target = min(c.ceiling, 4)
		if s.Headroom >= 128<<20 {
			target = c.ceiling
		}
	}
	if target <= c.current {
		c.current, c.pending, c.streak = target, 0, 0
		return c.current
	}
	if target != c.pending {
		c.pending, c.streak = target, 0
	}
	c.streak++
	if c.streak == 3 {
		c.current, c.pending, c.streak = target, 0, 0
	}
	return c.current
}

// policyForBoundCall uses one admission observation for both policies when
// adaptive workers are enabled. Plain and legacy dataflow calls are unchanged.
func (s *session) policyForBoundCall() workflow.Policy {
	if s.cachePressure == nil || !s.policy.AllowEmit {
		return s.policyForCall()
	}
	p := s.policy
	var sample core.ResourceSample
	if s.resourceSample != nil && p.Workers > 1 {
		sample = s.resourceSample()
		p.Workers = min(p.Workers, core.AdaptiveWorkers(sample))
	} else {
		sample = s.cacheSample()
	}
	// Never count a reused observation toward the recovery streak.
	if s.resourceWindow != nil {
		if s.cacheSeen == s.resourceWindow.sequence {
			return p
		}
		s.cacheSeen = s.resourceWindow.sequence
	}
	before := s.cachePressure.current
	if n := s.cachePressure.observe(sample); n != before {
		// The controller only emits capacities in the validated host range.
		_ = s.boundCache.SetMaxEntries(n)
	}
	return p
}
