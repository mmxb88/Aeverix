package core

import (
	"context"
	"fmt"
	"testing"
)

func TestCacheLRUHandleSurvivesEviction(t *testing.T) {
	var c Cache
	var saved [MaxCacheEntries]*Program
	for i := range saved {
		p, e := c.Get(fmt.Sprintf("emit %d;", i))
		if e != nil {
			t.Fatal(e)
		}
		saved[i] = p
	}
	if got, e := c.Get("emit 0;"); e != nil || got != saved[0] {
		t.Fatal("warm handle changed", e)
	}
	if _, e := c.Get("emit 100;"); e != nil {
		t.Fatal(e)
	}
	if got, e := c.Get("emit 0;"); e != nil || got != saved[0] {
		t.Fatal("MRU evicted", e)
	}
	if got, e := c.Get("emit 1;"); e != nil || got == saved[1] {
		t.Fatal("LRU retained", e)
	}
	for i, p := range saved {
		r, e := p.ExecuteContext(context.Background(), DefaultLimits(100))
		if e != nil || r.Output != fmt.Sprintf("%d\n", i) {
			t.Fatal(i, r, e)
		}
	}
}

func BenchmarkCacheEvictionMetadata(b *testing.B) {
	var c Cache
	p, e := Compile("emit 42;")
	if e != nil {
		b.Fatal(e)
	}
	compile := func(string) (*Program, error) { return p, nil }
	var keys [MaxCacheEntries + 1]string
	for i := range keys {
		keys[i] = fmt.Sprintf("emit %d;", i)
	}
	for i := 0; i < MaxCacheEntries; i++ {
		if _, e := c.get(keys[i], compile); e != nil {
			b.Fatal(e)
		}
	}
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if _, e := c.get(keys[(i+MaxCacheEntries)%len(keys)], compile); e != nil {
			b.Fatal(e)
		}
	}
}

func BenchmarkCacheEvictionCompile(b *testing.B) {
	var c Cache
	var keys [MaxCacheEntries + 1]string
	for i := range keys {
		keys[i] = fmt.Sprintf("emit %d;", i)
	}
	for i := 0; i < MaxCacheEntries; i++ {
		if _, e := c.Get(keys[i]); e != nil {
			b.Fatal(e)
		}
	}
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if _, e := c.Get(keys[(i+MaxCacheEntries)%len(keys)]); e != nil {
			b.Fatal(e)
		}
	}
}
