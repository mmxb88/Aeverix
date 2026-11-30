package core

import (
	"fmt"
	"sort"
	"strings"
	"sync"
)

// BoundCache is an opt-in, host-owned LRU for immutable prepared programs.
// Keys include exact source, canonical input schema and host permissions.
// Zero value is ready to use. Do not copy after use or share across trust domains.
// Retained key bytes and instructions are bounded, not total heap or RSS.
// No runtime inputs, outputs or per-execution limits are cached.
type BoundCache struct {
	mu, compileMu          sync.Mutex
	head, tail             *boundCacheEntry
	entries                map[boundCacheKey]*boundCacheEntry
	keyBytes, instructions int
	capacity               int // zero means default; explicit limit is encoded as n+1
}

type boundCacheKey struct {
	source, schema string
	policy         Permissions
}
type boundCacheEntry struct {
	key                 boundCacheKey
	program             *BoundProgram
	bytes, instructions int
	prev, next          *boundCacheEntry
}
type BoundCacheStats struct{ Entries, KeyBytes, Instructions int }

func (c *BoundCache) Stats() BoundCacheStats {
	c.mu.Lock()
	defer c.mu.Unlock()
	return BoundCacheStats{len(c.entries), c.keyBytes, c.instructions}
}

// Get requires trusted host permissions on every lookup. The caller must not
// mutate types concurrently. Execution still validates every input and limit.
func (c *BoundCache) Get(src string, types map[string]string, policy Permissions) (*BoundProgram, error) {
	if len(src) > MaxBytes || len(types) > MaxBoundInputs {
		return nil, fmt.Errorf("source or input count limit")
	}
	var names [MaxBoundInputs]string
	n := 0
	for name, typ := range types {
		if !boundName(name) || (typ != "int" && typ != "bool" && typ != "string" && typ != "ints") {
			return nil, fmt.Errorf("invalid input schema")
		}
		names[n] = name
		n++
	}
	sort.Strings(names[:n])
	var schema strings.Builder
	for _, name := range names[:n] {
		// Neither validated names nor types can contain these delimiters.
		schema.WriteString(name)
		schema.WriteByte(':')
		schema.WriteString(types[name])
		schema.WriteByte(';')
	}
	key := boundCacheKey{src, schema.String(), policy}
	if p := c.lookup(key); p != nil {
		return p, nil
	}
	c.compileMu.Lock()
	defer c.compileMu.Unlock()
	if p := c.lookup(key); p != nil {
		return p, nil
	}
	// Avoid retaining the backing allocation of caller-owned substrings.
	key.source = strings.Clone(src)
	ownedTypes := make(map[string]string, n)
	for _, name := range names[:n] {
		ownedTypes[strings.Clone(name)] = strings.Clone(types[name])
	}
	p, err := PrepareBound(key.source, ownedTypes, policy)
	if err != nil {
		return nil, err
	}
	bytes := len(key.source) + len(key.schema)
	instructions := len(p.program.main)
	for _, f := range p.program.funcs {
		instructions += len(f.code)
	}
	if bytes > MaxCacheSourceBytes || instructions > MaxCacheInstructions {
		return p, nil
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	limit := c.maxEntriesLocked()
	if limit == 0 {
		return p, nil
	}
	var entry *boundCacheEntry
	for len(c.entries) >= limit || c.keyBytes+bytes > MaxCacheSourceBytes || c.instructions+instructions > MaxCacheInstructions {
		entry = c.evictLocked()
	}
	if c.entries == nil {
		c.entries = make(map[boundCacheKey]*boundCacheEntry)
	}
	if entry == nil {
		entry = new(boundCacheEntry)
	}
	*entry = boundCacheEntry{key: key, program: p, bytes: bytes, instructions: instructions}
	c.pushFrontLocked(entry)
	c.entries[key] = entry
	c.keyBytes += bytes
	c.instructions += instructions
	return p, nil
}

func (c *BoundCache) lookup(key boundCacheKey) *BoundProgram {
	c.mu.Lock()
	defer c.mu.Unlock()
	if e := c.entries[key]; e != nil {
		if e != c.head {
			c.unlinkLocked(e)
			c.pushFrontLocked(e)
		}
		return e.program
	}
	return nil
}

// List operations require mu. Only cache metadata is mutable.
func (c *BoundCache) unlinkLocked(e *boundCacheEntry) {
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

func (c *BoundCache) pushFrontLocked(e *boundCacheEntry) {
	e.next = c.head
	if c.head != nil {
		c.head.prev = e
	} else {
		c.tail = e
	}
	c.head = e
}
