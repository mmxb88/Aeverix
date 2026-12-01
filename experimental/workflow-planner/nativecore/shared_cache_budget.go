package core

import "fmt"

// Private opt-in partition of retention limits for one plain cache and one
// bound cache. Not a shared program store, a physical memory reservation,
// or a limit on live program handles or compilation scratch memory.
// No cross-cache lookups or trust-domain changes. The owner chooses an
// explicit split, and unused quota is not automatically borrowed.
type sharedCacheBudget struct {
	plain *Cache
	bound *BoundCache
}

func validSharedCacheSplit(total, plain int) bool {
	return total >= 0 && total <= MaxCacheEntries && plain >= 0 && plain <= total
}

func (c *Cache) retentionLimitsLocked() (int,int,int) {
	if c.sharedRetention {
		return c.maxEntriesLocked(), c.sharedBytes, c.sharedInstructions
	}
	return c.maxEntriesLocked(), MaxCacheSourceBytes, MaxCacheInstructions
}

func (c *BoundCache) retentionLimitsLocked() (int,int,int) {
	if c.sharedRetention {
		return c.maxEntriesLocked(), c.sharedBytes, c.sharedInstructions
	}
	return c.maxEntriesLocked(), MaxCacheSourceBytes, MaxCacheInstructions
}

// All pair operations acquire plain.mu then bound.mu. Individual cache
// operations acquire only their own mutex; compilation locks are never
// acquired here. Once attached, direct individual ceiling updates reject.
// The caches and their owner are retained for their shared lifetime.
func newSharedCacheBudget(plain *Cache, bound *BoundCache, total, plainEntries int) (*sharedCacheBudget,error) {
	if plain == nil || bound == nil || !validSharedCacheSplit(total,plainEntries) {
		return nil,fmt.Errorf("invalid shared cache budget")
	}
	p := &sharedCacheBudget{plain:plain,bound:bound}
	plain.mu.Lock()
	defer plain.mu.Unlock()
	bound.mu.Lock()
	defer bound.mu.Unlock()
	if plain.sharedRetention || bound.sharedRetention {
		return nil,fmt.Errorf("cache already has shared retention owner")
	}
	plain.sharedRetention,bound.sharedRetention = true,true
	p.applyLocked(total,plainEntries)
	return p,nil
}

func (p *sharedCacheBudget) setCapacity(total, plainEntries int) error {
	if p == nil || p.plain == nil || p.bound == nil || !validSharedCacheSplit(total,plainEntries) {
		return fmt.Errorf("invalid shared cache budget")
	}
	p.plain.mu.Lock()
	defer p.plain.mu.Unlock()
	p.bound.mu.Lock()
	defer p.bound.mu.Unlock()
	p.applyLocked(total,plainEntries)
	return nil
}

// Source/key bytes and retained instruction quotas scale with the assigned
// fraction of the historical 16-entry maximum. Sum of quotas cannot exceed
// either historical limit, including when total is smaller than 16.
// Holding both locks prevents insertions into either cache during repartition.
func (p *sharedCacheBudget) applyLocked(total, plainEntries int) {
	a,b := p.plain,p.bound
	boundEntries := total-plainEntries
	a.capacity,b.capacity = plainEntries+1,boundEntries+1
	a.sharedBytes = MaxCacheSourceBytes*plainEntries/MaxCacheEntries
	b.sharedBytes = MaxCacheSourceBytes*boundEntries/MaxCacheEntries
	a.sharedInstructions = MaxCacheInstructions*plainEntries/MaxCacheEntries
	b.sharedInstructions = MaxCacheInstructions*boundEntries/MaxCacheEntries
	for len(a.entries)>plainEntries || a.sourceBytes>a.sharedBytes || a.instructions>a.sharedInstructions {
		a.evictPlainLocked()
	}
	for len(b.entries)>boundEntries || b.keyBytes>b.sharedBytes || b.instructions>b.sharedInstructions {
		b.evictLocked()
	}
	if plainEntries==0 {
		a.entries=nil
		a.head,a.tail=nil,nil
	}
	if boundEntries==0 {
		b.entries=nil
		b.head,b.tail=nil,nil
	}
}

// Coherent snapshot under the same lock order. Independent Stats calls are
// not a simultaneous view during repartitioning.
type sharedCacheStats struct {
	plain CacheStats
	bound BoundCacheStats
	plainEntries,boundEntries int
	plainBytes,boundBytes int
	plainInstructions,boundInstructions int
}

func (p *sharedCacheBudget) stats() sharedCacheStats {
	a,b:=p.plain,p.bound
	a.mu.Lock()
	defer a.mu.Unlock()
	b.mu.Lock()
	defer b.mu.Unlock()
	ae,ab,ai:=a.retentionLimitsLocked()
	be,bb,bi:=b.retentionLimitsLocked()
	return sharedCacheStats{
		plain:CacheStats{len(a.entries),a.sourceBytes,a.instructions},
		bound:BoundCacheStats{len(b.entries),b.keyBytes,b.instructions},
		plainEntries:ae,boundEntries:be,plainBytes:ab,boundBytes:bb,
		plainInstructions:ai,boundInstructions:bi,
	}
}
