package core

import (
	"context"
	"fmt"
	"sync"
	"testing"
)

func TestBoundCacheCapacityLRU(t *testing.T) {
	var c BoundCache
	grant := Permissions{AllowEmit: true}
	get := func(n int) *BoundProgram {
		t.Helper()
		p, err := c.Get(fmt.Sprintf("emit %d;", n), nil, grant)
		if err != nil {
			t.Fatal(err)
		}
		return p
	}
	first, second, third := get(1), get(2), get(3)
	if get(1) != first {
		t.Fatal("warm hit")
	}
	if err := c.SetMaxEntries(2); err != nil || c.Stats().Entries != 2 {
		t.Fatal(err, c.Stats())
	}
	if get(1) != first || get(3) != third || get(2) == second {
		t.Fatal("incorrect eviction")
	}
	before := c.Stats()
	for _, n := range []int{-1, MaxCacheEntries + 1} {
		if err := c.SetMaxEntries(n); err == nil || c.Stats() != before {
			t.Fatal(err, c.Stats())
		}
	}
	if err := c.SetMaxEntries(0); err != nil || c.Stats() != (BoundCacheStats{}) || c.entries != nil {
		t.Fatal(err, c.Stats())
	}
	if get(1) == get(1) || c.Stats() != (BoundCacheStats{}) {
		t.Fatal("disabled retention")
	}
	r, err := first.RunContext(context.Background(), nil, DefaultLimits(100))
	if err != nil || r.Values == nil || *(*r.Values)[0].Int != "1" {
		t.Fatal(r, err)
	}
	if err := c.SetMaxEntries(1); err != nil {
		t.Fatal(err)
	}
	if get(4) != get(4) || c.Stats().Entries != 1 {
		t.Fatal(c.Stats())
	}
}

func TestBoundCacheCapacityConcurrent(t *testing.T) {
	var c BoundCache
	var wg sync.WaitGroup
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			for j := 0; j < 32; j++ {
				if i == 0 {
					if err := c.SetMaxEntries(j % 5); err != nil {
						t.Error(err)
					}
				} else {
					if _, err := c.Get(fmt.Sprintf("emit %d;", (i+j)%20), nil, Permissions{AllowEmit: true}); err != nil {
						t.Error(err)
					}
				}
				s := c.Stats()
				if s.Entries > MaxCacheEntries || s.KeyBytes > MaxCacheSourceBytes || s.Instructions > MaxCacheInstructions {
					t.Error(s)
				}
			}
		}(i)
	}
	wg.Wait()
	if err := c.SetMaxEntries(0); err != nil || c.Stats() != (BoundCacheStats{}) {
		t.Fatal(err, c.Stats())
	}
}
