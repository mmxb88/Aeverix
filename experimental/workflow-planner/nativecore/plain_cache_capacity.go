package core

import "fmt"

// Private opt-in retention control for the plain compilation cache. The zero
// value keeps the historical capacity. A reduction evicts LRU metadata but
// does not mutate programs held by running tasks or callers. Compilations
// already in flight consult the current ceiling when inserting.
// No compileMu acquisition, forced GC, or physical memory guarantee.
func (c *Cache) setMaxEntries(n int) error {
	if n < 0 || n > MaxCacheEntries {
		return fmt.Errorf("invalid plain cache capacity")
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.sharedRetention {
		return fmt.Errorf("cache capacity owned by shared retention budget")
	}
	c.capacity = n + 1
	for len(c.entries) > n {
		c.evictPlainLocked()
	}
	if n == 0 {
		c.entries = nil
		c.head, c.tail = nil, nil
	}
	return nil
}

func (c *Cache) maxEntriesLocked() int {
	if c.capacity == 0 {
		return MaxCacheEntries
	}
	return c.capacity - 1
}

// Requires c.mu and a nonempty cache. Reuse only detached metadata, never
// mutate the immutable program. Clear all references before returning.
func (c *Cache) evictPlainLocked() *cacheEntry {
	old := c.tail
	delete(c.entries, old.src)
	c.unlink(old)
	c.sourceBytes -= len(old.src)
	c.instructions -= old.instructions
	*old = cacheEntry{}
	return old
}
