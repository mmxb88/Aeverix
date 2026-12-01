package core

import (
	"fmt"
	"sync"
)

// Private opt-in integration of the validated planner, dispatch gate and
// two-cache retention owner. No new sampling goroutine or public wiring.
// Host supplies trusted monotonic sample IDs and a fixed plain-cache weight
// in sixteenths; no borrowing or automatic workload prediction. Bound-cache
// execution outside this Scheduler is not counted as a scheduler worker.
// All limits are advisory or logical retention bounds, not physical RAM.
type sharedResourceController struct {
	mu sync.Mutex
	scheduler *Scheduler
	budget *sharedCacheBudget
	workerCeiling,cacheCeiling,plainWeight int
	current,pending coordinatedResourceTargets
	last uint64
	streak int
	stopped bool
	scratchBusy bool // one admitted adaptive collection index; guarded by mu
}

func newSharedResourceController(s *Scheduler, bound *BoundCache, workers, entries, plainWeight int)(*sharedResourceController,error){
	if s==nil||bound==nil||workers<1||workers>MaxSchedulerWorkers||entries<0||entries>MaxCacheEntries||plainWeight<0||plainWeight>MaxCacheEntries {
		return nil,fmt.Errorf("invalid integrated resource configuration")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.closed||s.stopMonitor!=nil||s.sharedBudget!=nil||s.outstanding!=0||workers>s.maxWorkers {
		return nil,fmt.Errorf("integrated controller requires idle fixed scheduler")
	}
	// Attach both caches atomically before changing the worker gate. A
	// rejected attachment leaves the scheduler and unowned cache unchanged.
	b,e:=newSharedCacheBudget(&s.cache,bound,0,0)
	if e!=nil{return nil,e}
	s.sharedBudget=b
	s.limit=1
	s.cond.Broadcast()
	return &sharedResourceController{scheduler:s,budget:b,workerCeiling:workers,cacheCeiling:entries,plainWeight:plainWeight,current:coordinatedResourceTargets{workers:1}},nil
}

func (c *sharedResourceController) observe(id uint64,s ResourceSample)(coordinatedResourceTargets,error){
	c.mu.Lock()
	defer c.mu.Unlock()
	// Lock order controller -> scheduler -> plain cache -> bound cache.
	// Workers release cache locks before taking scheduler.mu on completion.
	// Neither cache's compileMu is acquired here or during Close.
	c.scheduler.mu.Lock()
	defer c.scheduler.mu.Unlock()
	if c.scheduler.closed {
		// Close already set both retention ceilings to zero under this
		// scheduler lock. Any in-flight insertion sees zero.
		c.current=coordinatedResourceTargets{workers:1}
		c.pending,c.streak=coordinatedResourceTargets{},0
		c.stopped=true
		return c.current,ErrSchedulerClosed
	}
	if c.stopped||id==0||id<c.last{return c.current,fmt.Errorf("invalid or stopped resource observation")}
	fresh:=id>c.last
	c.last=id
	target,e:=planCoordinatedResources(s,c.workerCeiling,c.cacheCeiling,c.scheduler.active)
	if e!=nil{return c.current,e}
	lower:=coordinatedResourceTargets{
		workers:min(c.current.workers,target.workers),
		cacheEntries:min(c.current.cacheEntries,target.cacheEntries),
		allowScratch:c.current.allowScratch&&target.allowScratch,
	}
	next:=lower
	switch {
	case lower!=c.current:
		c.pending,c.streak=coordinatedResourceTargets{},0
	case target==c.current:
		c.pending,c.streak=coordinatedResourceTargets{},0
	case fresh:
		if c.pending!=target{c.pending,c.streak=target,0}
		c.streak++
		if c.streak>=3{next=target;c.pending,c.streak=coordinatedResourceTargets{},0}
	case c.pending!=target:
		c.pending,c.streak=coordinatedResourceTargets{},0
	}

	if !next.allowScratch{c.current.allowScratch=false}
	if next.workers<c.current.workers{
		c.scheduler.limit=next.workers
		c.current.workers=next.workers
	}
	// Stable configured split, rounding down for the plain cache. Sum of
	// quotas is still exact. Repartition only when total retention changes.
	if next.cacheEntries!=c.current.cacheEntries{
		plain:=next.cacheEntries*c.plainWeight/MaxCacheEntries
		if e:=c.budget.setCapacity(next.cacheEntries,plain);e!=nil{
			_ = c.budget.setCapacity(0,0)
			c.scheduler.limit=1
			c.current=coordinatedResourceTargets{workers:1}
			c.pending,c.streak=coordinatedResourceTargets{},0
			c.stopped=true
			c.scheduler.cond.Broadcast()
			return c.current,e
		}
	}
	c.scheduler.limit=next.workers
	c.current=next
	c.scheduler.cond.Broadcast()
	return c.current,nil
}
