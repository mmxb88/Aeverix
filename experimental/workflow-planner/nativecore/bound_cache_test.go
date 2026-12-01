package core

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"testing"
)

func TestBoundCacheSchemaAndAuthorization(t *testing.T) {
	var c BoundCache
	grant := Permissions{AllowEmit: true}
	src := "emit input_a;"
	p, err := c.Get(src, map[string]string{"input_a": "int", "input_b": "bool"}, grant)
	if err != nil {
		t.Fatal(err)
	}
	q, err := c.Get(src, map[string]string{"input_b": "bool", "input_a": "int"}, grant)
	if err != nil || p != q {
		t.Fatal(err)
	}
	q, err = c.Get(src, map[string]string{"input_a": "bool", "input_b": "bool"}, grant)
	if err != nil || p == q {
		t.Fatal(err)
	}
	if q, err := c.Get(src, map[string]string{"input_a": "int", "input_b": "bool"}, Permissions{}); q != nil || !errors.Is(err, ErrPermission) {
		t.Fatal(q, err)
	}
	if c.Stats().Entries != 2 {
		t.Fatal(c.Stats())
	}
	for _, schema := range []map[string]string{{"input_bad;": "int"}, {"input_a": "invalid"}} {
		if q, err := c.Get(src, schema, grant); q != nil || err == nil {
			t.Fatal(q, err)
		}
	}
}

func TestBoundCacheValuesAndLimits(t *testing.T) {
	var c BoundCache
	types := map[string]string{"input_x": "int"}
	p, err := c.Get("emit input_x * 7;", types, Permissions{AllowEmit: true})
	if err != nil {
		t.Fatal(err)
	}
	types["input_x"] = "bool"
	for _, n := range []string{"6", "9"} {
		got, e := p.RunContext(context.Background(), map[string]Value{"input_x": {Type: "int", Int: &n}}, DefaultLimits(100))
		want := map[string]string{"6": "42", "9": "63"}[n]
		if e != nil || got.Values == nil || *(*got.Values)[0].Int != want {
			t.Fatal(got, e)
		}
	}
	n := "6"
	input := map[string]Value{"input_x": {Type: "int", Int: &n}}
	if got, e := p.RunContext(context.Background(), input, DefaultLimits(1)); e == nil || got.Values != nil {
		t.Fatal(got, e)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if got, e := p.RunContext(ctx, input, DefaultLimits(100)); e == nil || got.Values != nil {
		t.Fatal(got, e)
	}
}

func TestBoundCacheEvictionAndConcurrentHits(t *testing.T) {
	var c BoundCache
	grant := Permissions{AllowEmit: true}
	const src = "emit input_x;"
	types := map[string]string{"input_x": "int"}
	first, e := c.Get(src, types, grant)
	if e != nil {
		t.Fatal(e)
	}
	var wg sync.WaitGroup
	for i := 0; i < 64; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			p, e := c.Get(src, types, grant)
			if e != nil || p != first {
				t.Error(p, e)
			}
		}()
	}
	wg.Wait()
	for i := 0; i < MaxCacheEntries; i++ {
		if _, e := c.Get(fmt.Sprintf("emit %d;", i), nil, grant); e != nil {
			t.Fatal(e)
		}
	}
	stats := c.Stats()
	if stats.Entries != MaxCacheEntries || stats.KeyBytes > MaxCacheSourceBytes || stats.Instructions > MaxCacheInstructions {
		t.Fatal(stats)
	}
	p, e := c.Get(src, types, grant)
	if e != nil || p == first {
		t.Fatal(p, e)
	}
}

func BenchmarkBoundCache(b *testing.B) {
	const src = "emit input_x * 7;"
	types := map[string]string{"input_x": "int"}
	grant := Permissions{AllowEmit: true}
	n := "6"
	inputs := map[string]Value{"input_x": {Type: "int", Int: &n}}
	for _, cached := range []bool{false, true} {
		name := "fresh"
		if cached {
			name = "cached"
		}
		b.Run(name, func(b *testing.B) {
			var c BoundCache
			if cached {
				if _, e := c.Get(src, types, grant); e != nil {
					b.Fatal(e)
				}
			}
			b.ReportAllocs()
			b.ResetTimer()
			for i := 0; i < b.N; i++ {
				var p *BoundProgram
				var e error
				if cached {
					p, e = c.Get(src, types, grant)
				} else {
					p, e = PrepareBound(src, types, grant)
				}
				if e != nil {
					b.Fatal(e)
				}
				got, e := p.RunContext(context.Background(), inputs, DefaultLimits(100))
				if e != nil || got.Values == nil || *(*got.Values)[0].Int != "42" {
					b.Fatal(got, e)
				}
			}
		})
	}
}
