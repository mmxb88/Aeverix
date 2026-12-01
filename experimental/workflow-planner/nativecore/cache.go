package core

import (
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
	prev, next   *cacheEntry
}
type Cache struct {
	mu                        sync.Mutex
	compileMu                 sync.Mutex // serializes misses without blocking hits
	head, tail                *cacheEntry
	entries                   map[string]*cacheEntry
	sourceBytes, instructions int
	capacity int // zero means historical default; explicit ceiling encoded as n+1
	sharedRetention bool // guarded by mu; only the owning pair may resize
	sharedBytes, sharedInstructions int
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
		if e != c.head {
			c.unlink(e)
			c.pushFront(e)
		}
		return e.program
	}
	return nil
}

// List operations require mu. Only cache metadata is mutable; returned
// programs remain immutable and independent of node eviction or reuse.
func (c *Cache) unlink(e *cacheEntry) {
	if e.prev != nil {
		e.prev.next = e.next
	} else {
		c.head = e.next
	}
	if e.next != nil {
		e.next.prev = e.prev
	} else {
		c.tail = e.prev
	}
	e.prev, e.next = nil, nil
}
func (c *Cache) pushFront(e *cacheEntry) {
	e.next = c.head
	if c.head != nil {
		c.head.prev = e
	} else {
		c.tail = e
	}
	c.head = e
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
	limit, byteLimit, instructionLimit := c.retentionLimitsLocked()
	if limit == 0 || len(src) > byteLimit || n > instructionLimit {
		return p, nil
	}
	var entry *cacheEntry
	for len(c.entries) >= limit || c.sourceBytes+len(src) > byteLimit || c.instructions+n > instructionLimit {
		entry = c.evictPlainLocked()
	}
	if c.entries == nil {
		c.entries = make(map[string]*cacheEntry)
	}
	if entry == nil {
		entry = new(cacheEntry)
	}
	*entry = cacheEntry{src: src, program: p, instructions: n}
	c.pushFront(entry)
	c.entries[src] = entry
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
