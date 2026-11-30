package core

import (
	"container/list"
	"context"
	"fmt"
	"strings"
	"sync"
)

// Cache bounds retained source bytes and instructions, not Go heap or RSS.
// A separate per-execution instruction budget is always required.
const MaxCacheEntries = 16
const MaxCacheSourceBytes = 128 << 10
const MaxCacheInstructions = 32768

type cacheEntry struct {
	src          string
	program      *Program
	instructions int
}
type Cache struct {
	mu                        sync.Mutex
	compileMu                 sync.Mutex // serializes misses without blocking hits
	order                     list.List
	entries                   map[string]*list.Element
	sourceBytes, instructions int
}
type CacheStats struct{ Entries, SourceBytes, Instructions int }

func (c *Cache) Stats() CacheStats {
	c.mu.Lock()
	defer c.mu.Unlock()
	return CacheStats{len(c.entries), c.sourceBytes, c.instructions}
}
func (c *Cache) Get(src string) (*Program, error) {
	return c.get(src, Compile)
}

// lookup updates LRU order under the caller's lock.
func (c *Cache) lookup(src string) *Program {
	if e := c.entries[src]; e != nil {
		c.order.MoveToFront(e)
		return e.Value.(cacheEntry).program
	}
	return nil
}

func (c *Cache) get(src string, compile func(string) (*Program, error)) (*Program, error) {
	if len(src) > MaxBytes {
		return nil, fmt.Errorf("source limit")
	}
	c.mu.Lock()
	p := c.lookup(src)
	c.mu.Unlock()
	if p != nil {
		return p, nil
	}
	// At most one compilation per cache is active. Recheck after waiting:
	// another caller may already have compiled this source.
	c.compileMu.Lock()
	defer c.compileMu.Unlock()
	c.mu.Lock()
	p = c.lookup(src)
	c.mu.Unlock()
	if p != nil {
		return p, nil
	}
	// Do not retain the backing allocation of a caller-owned substring.
	src = strings.Clone(src)
	p, e := compile(src)
	if e != nil {
		return nil, e
	}
	n := len(p.main)
	for _, f := range p.funcs {
		n += len(f.code)
	}
	if n > MaxCacheInstructions {
		return p, nil
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	for len(c.entries) >= MaxCacheEntries || c.sourceBytes+len(src) > MaxCacheSourceBytes || c.instructions+n > MaxCacheInstructions {
		old := c.order.Back()
		v := old.Value.(cacheEntry)
		delete(c.entries, v.src)
		c.order.Remove(old)
		c.sourceBytes -= len(v.src)
		c.instructions -= v.instructions
	}
	if c.entries == nil {
		c.entries = make(map[string]*list.Element)
	}
	c.entries[src] = c.order.PushFront(cacheEntry{src, p, n})
	c.sourceBytes += len(src)
	c.instructions += n
	return p, nil
}
func (c *Cache) Run(src string, budget int) (Result, error) {
	return c.RunWithLimits(src, DefaultLimits(budget))
}
func (c *Cache) RunWithLimits(src string, limits Limits) (Result, error) {
	return c.RunContext(context.Background(), src, limits)
}

func (c *Cache) RunContext(ctx context.Context, src string, limits Limits) (Result, error) {
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	if e := limits.Validate(); e != nil {
		return Result{}, e
	}
	p, e := c.Get(src)
	if e != nil {
		return Result{}, e
	}
	return p.ExecuteContext(ctx, limits)
}
