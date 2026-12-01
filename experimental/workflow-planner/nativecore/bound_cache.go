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
	sharedRetention bool // guarded by mu; only the owning pair may resize
	sharedBytes, sharedInstructions int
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
	// Names are at most 64 bytes, types at most six, plus two delimiters.
	// Keep the temporary canonical key on the stack; only retained keys own bytes.
	var scratch [MaxBoundInputs * (64 + 6 + 2)]byte
	schema := scratch[:0]
	for _, name := range names[:n] {
		schema = append(schema, name...)
		schema = append(schema, ':')
		schema = append(schema, types[name]...)
		schema = append(schema, ';')
	}
	if p := c.lookup(src, schema, policy); p != nil {
		return p, nil
	}
	c.compileMu.Lock()
	defer c.compileMu.Unlock()
	if p := c.lookup(src, schema, policy); p != nil {
		return p, nil
	}
	// Avoid retaining the backing allocation of caller-owned substrings.
	source := strings.Clone(src)
	ownedTypes := make(map[string]string, n)
	for _, name := range names[:n] {
		ownedTypes[strings.Clone(name)] = strings.Clone(types[name])
	}
	p, err := PrepareBound(source, ownedTypes, policy)
	if err != nil {
		return nil, err
	}
	bytes := len(source) + len(schema)
	instructions := len(p.program.main)
	for _, f := range p.program.funcs {
		instructions += len(f.code)
	}
	if bytes > MaxCacheSourceBytes || instructions > MaxCacheInstructions {
		return p, nil
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	limit, byteLimit, instructionLimit := c.retentionLimitsLocked()
	if limit == 0 || bytes > byteLimit || instructions > instructionLimit {
		return p, nil
	}
	var entry *boundCacheEntry
	for len(c.entries) >= limit || c.keyBytes+bytes > byteLimit || c.instructions+instructions > instructionLimit {
		entry = c.evictLocked()
	}
	if c.entries == nil {
		c.entries = make(map[boundCacheKey]*boundCacheEntry)
	}
	if entry == nil {
		entry = new(boundCacheEntry)
	}
	key := boundCacheKey{source, string(schema), policy}
	*entry = boundCacheEntry{key: key, program: p, bytes: bytes, instructions: instructions}
	c.pushFrontLocked(entry)
	c.entries[key] = entry
	c.keyBytes += bytes
	c.instructions += instructions
	return p, nil
}

func (c *BoundCache) lookup(src string, schema []byte, policy Permissions) *BoundProgram {
	c.mu.Lock()
	defer c.mu.Unlock()
	if e := c.head; e != nil && e.key.source == src && e.key.policy == policy && e.key.schema == string(schema) {
		return e.program
	}
	if e := c.entries[boundCacheKey{src, string(schema), policy}]; e != nil {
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
