package core

import (
	"fmt"
	"sync"
)

// Private opt-in controller for a dedicated fixed Scheduler and a separate
// host-owned BoundCache. The host must not change either ceiling concurrently
// or attach another adaptive controller. The Scheduler's own plain Cache is
// not controlled here. Caller supplies monotonic observation IDs from a
// trusted sampler, with the same ID for reused observations. No goroutine,
// polling, physical reservation, or public runtime integration is added.
//
// Current and pending targets are advisory. Reductions precede increases.
// A failed scheduler update (including Close) disables optional work and
// cache retention; the controller cannot make a closed scheduler runnable.
type coordinatedResourceController struct {
	mu sync.Mutex
	scheduler *Scheduler
	cache *BoundCache
	workerCeiling, cacheCeiling int
	current, pending coordinatedResourceTargets
	last uint64
	streak int
	stopped bool
}

// The host must supply fresh dedicated components before admitting work.
// Start conservatively and preserve the configured scheduler worker maximum.
func newCoordinatedResourceController(s *Scheduler, cache *BoundCache, workers, entries int) (*coordinatedResourceController, error) {
	if s == nil || cache == nil || workers < 1 || workers > MaxSchedulerWorkers || entries < 0 || entries > MaxCacheEntries {
		return nil, fmt.Errorf("invalid coordinated controller configuration")
	}
	s.mu.Lock()
	if s.closed || s.stopMonitor != nil || s.outstanding != 0 || workers > s.maxWorkers {
		s.mu.Unlock()
		return nil, fmt.Errorf("controller requires idle fixed scheduler")
	}
	s.mu.Unlock()
	if err := s.SetWorkerLimit(1); err != nil {
		return nil, err
	}
	if err := cache.SetMaxEntries(0); err != nil {
		return nil, err
	}
	return &coordinatedResourceController{scheduler:s,cache:cache,workerCeiling:workers,cacheCeiling:entries,current:coordinatedResourceTargets{workers:1}},nil
}

// observe serializes policy application, not actual worker executions. A
// repeated observation may reduce limits (e.g. newly detected draining), but
// never advances the recovery streak. Older or zero IDs are rejected. Growth
// requires three consecutive fresh equal target vectors. An intermediate
// reduction resets the recovery streak, so resources never grow in that step.
func (c *coordinatedResourceController) observe(id uint64, s ResourceSample) (coordinatedResourceTargets,error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.stopped || id == 0 || id < c.last {
		return c.current,fmt.Errorf("invalid or stopped resource observation")
	}
	fresh := id > c.last
	c.last = id
	active := c.scheduler.Stats().Active
	target, err := planCoordinatedResources(s,c.workerCeiling,c.cacheCeiling,active)
	if err != nil { return c.current,err }
	lower := coordinatedResourceTargets{
		workers:min(c.current.workers,target.workers),
		cacheEntries:min(c.current.cacheEntries,target.cacheEntries),
		allowScratch:c.current.allowScratch && target.allowScratch,
	}
	next := lower
	switch {
	case lower != c.current:
		c.pending,c.streak = coordinatedResourceTargets{},0
	case target == c.current:
		c.pending,c.streak = coordinatedResourceTargets{},0
	case fresh:
		if c.pending != target {
			c.pending,c.streak = target,0
		}
		c.streak++
		if c.streak >= 3 {
			next = target
			c.pending,c.streak = coordinatedResourceTargets{},0
		}
	case c.pending != target:
		// A reused observation cannot count toward an increase.
		c.pending,c.streak = coordinatedResourceTargets{},0
	}

	// Disable optional scratch before changing any other target. On a worker
	// decrease, gate dispatch before eviction. Eviction does not invalidate
	// live immutable program handles. No inference of physically freed RAM.
	if !next.allowScratch { c.current.allowScratch = false }
	if next.workers < c.current.workers {
		if err := c.scheduler.SetWorkerLimit(next.workers); err != nil {
			return c.stopLocked(err)
		}
		c.current.workers = next.workers
	}
	if next.cacheEntries < c.current.cacheEntries {
		if err := c.cache.SetMaxEntries(next.cacheEntries); err != nil {
			return c.stopLocked(err)
		}
		c.current.cacheEntries = next.cacheEntries
	}
	// Always check the scheduler even when the ceiling is unchanged; Close
	// must not leave a successful observation claiming usable resources.
	if err := c.scheduler.SetWorkerLimit(next.workers); err != nil {
		return c.stopLocked(err)
	}
	c.current.workers = next.workers
	if next.cacheEntries > c.current.cacheEntries {
		if err := c.cache.SetMaxEntries(next.cacheEntries); err != nil {
			return c.stopLocked(err)
		}
		c.current.cacheEntries = next.cacheEntries
	}
	c.current.allowScratch = next.allowScratch
	return c.current,nil
}

func (c *coordinatedResourceController) stopLocked(err error) (coordinatedResourceTargets,error) {
	// Only zero is requested here; valid for every BoundCache.
	_ = c.cache.SetMaxEntries(0)
	c.current.cacheEntries,c.current.allowScratch = 0,false
	c.stopped = true
	c.pending,c.streak = coordinatedResourceTargets{},0
	return c.current,err
}
