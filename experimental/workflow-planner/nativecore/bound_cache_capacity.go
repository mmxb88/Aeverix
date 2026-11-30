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
	c.capacity = n + 1
	for len(c.entries) > n {
		c.evictLocked()
	}
	if n == 0 {
		c.entries = nil
		c.order.Init()
	}
	return nil
}

func (c *BoundCache) maxEntriesLocked() int {
	if c.capacity == 0 {
		return MaxCacheEntries
	}
	return c.capacity - 1
}

func (c *BoundCache) evictLocked() {
	old := c.order.Back()
	v := old.Value.(boundCacheEntry)
	delete(c.entries, v.key)
	c.order.Remove(old)
	c.keyBytes -= v.bytes
	c.instructions -= v.instructions
}
