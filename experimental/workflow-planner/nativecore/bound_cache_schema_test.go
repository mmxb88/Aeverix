package core

import (
	"fmt"
	"strings"
	"testing"
)

func boundCacheSchemaFixture(n int) map[string]string {
	m := make(map[string]string, n)
	for i := 0; i < n; i++ {
		m[fmt.Sprintf("input_%02d%s", i, strings.Repeat("x", 56))] = "string"
	}
	return m
}
func TestBoundCacheFullSchema(t *testing.T) {
	var c BoundCache
	g := Permissions{AllowEmit: true}
	m := boundCacheSchemaFixture(MaxBoundInputs)
	p, e := c.Get("emit 1;", m, g)
	if e != nil {
		t.Fatal(e)
	}
	for i := 0; i < 100; i++ {
		q, e := c.Get("emit 1;", m, g)
		if e != nil || q != p {
			t.Fatal(e)
		}
	}
	for k := range m {
		m[k] = "bool"
		break
	}
	q, e := c.Get("emit 1;", m, g)
	if e != nil || q == p {
		t.Fatal(e)
	}
	if q, e := c.Get("emit 1;", m, Permissions{}); e == nil || q != nil {
		t.Fatal(e)
	}
	if c.Stats().Entries != 2 {
		t.Fatal(c.Stats())
	}
}
func BenchmarkBoundCacheSchemaHits(b *testing.B) {
	for _, n := range []int{1, 4, 16} {
		for _, alternate := range []bool{false, true} {
			b.Run(fmt.Sprintf("%d/alternate=%t", n, alternate), func(b *testing.B) {
				var c BoundCache
				g := Permissions{AllowEmit: true}
				m := boundCacheSchemaFixture(n)
				keys := []string{"emit 1;", "emit 2;"}
				if !alternate {
					keys = keys[:1]
				}
				for _, k := range keys {
					if _, e := c.Get(k, m, g); e != nil {
						b.Fatal(e)
					}
				}
				b.ReportAllocs()
				b.ResetTimer()
				for i := 0; i < b.N; i++ {
					if _, e := c.Get(keys[i%len(keys)], m, g); e != nil {
						b.Fatal(e)
					}
				}
			})
		}
	}
}
