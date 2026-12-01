package core

import (
	"context"
	"fmt"
	"testing"
)

// A returned handle must survive repeated reuse of its former cache node.
func TestBoundCacheRecycledHandle(t *testing.T) {
	var c BoundCache
	grant := Permissions{AllowEmit: true}
	types := map[string]string{"input_x": "int"}
	if err := c.SetMaxEntries(1); err != nil {
		t.Fatal(err)
	}
	p, err := c.Get("emit input_x;", types, grant)
	if err != nil {
		t.Fatal(err)
	}
	for i := 0; i < 64; i++ {
		if _, err := c.Get(fmt.Sprintf("emit %d;", i), nil, grant); err != nil {
			t.Fatal(err)
		}
	}
	if err := c.SetMaxEntries(0); err != nil || c.Stats() != (BoundCacheStats{}) {
		t.Fatal(err, c.Stats())
	}
	n := "42"
	r, err := p.RunContext(context.Background(), map[string]Value{"input_x": {Type: "int", Int: &n}}, DefaultLimits(100))
	if err != nil || r.Values == nil || len(*r.Values) != 1 || (*r.Values)[0].Int == nil || *(*r.Values)[0].Int != n {
		t.Fatal(r, err)
	}
}

func BenchmarkBoundCacheEvictionCompile(b *testing.B) {
	var c BoundCache
	grant := Permissions{AllowEmit: true}
	types := map[string]string{"input_x": "int"}
	var keys [MaxCacheEntries + 1]string
	for i := range keys {
		keys[i] = fmt.Sprintf("emit input_x + %d;", i)
	}
	for i := 0; i < MaxCacheEntries; i++ {
		if _, err := c.Get(keys[i], types, grant); err != nil {
			b.Fatal(err)
		}
	}
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if _, err := c.Get(keys[(i+MaxCacheEntries)%len(keys)], types, grant); err != nil {
			b.Fatal(err)
		}
	}
}
