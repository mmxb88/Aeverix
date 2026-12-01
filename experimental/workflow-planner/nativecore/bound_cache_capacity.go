package core

import "fmt"

// SetMaxEntries changes the host-owned retention ceiling, from zero (no
// retention) to MaxCacheEntries. Existing handles remain valid. This bounds
// retained entries, not live heap or RSS. In-flight compilations obey the
// current ceiling at insertion. The zero-value cache retains the old default.
func (c *BoundCache) SetMaxEntries(n int) error {
	if n < 0 || n > MaxCacheEntries {
		return fmt.Errorf("invalid bound cache capacity")
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.sharedRetention {
		return fmt.Errorf("cache capacity owned by shared retention budget")
	}
	c.capacity = n + 1
	for len(c.entries) > n {
		c.evictLocked()
	}
	if n == 0 {
		c.entries = nil
		c.head, c.tail = nil, nil
	}
	return nil
}

func (c *BoundCache) maxEntriesLocked() int {
	if c.capacity == 0 {
		return MaxCacheEntries
	}
	return c.capacity - 1
}

func (c *BoundCache) evictLocked() *boundCacheEntry {
	old := c.tail
	delete(c.entries, old.key)
	c.unlinkLocked(old)
	c.keyBytes -= old.bytes
	c.instructions -= old.instructions
	// The caller may reuse this node; do not retain evicted programs or keys.
	*old = boundCacheEntry{}
	return old
}
