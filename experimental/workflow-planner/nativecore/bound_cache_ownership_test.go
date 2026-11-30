package core

import (
	"context"
	"fmt"
	"testing"
)

// Both public preparation paths isolate the results from later caller edits.
func TestPreparedBoundOwnsCallerSchema(t *testing.T) {
	var cache BoundCache
	grant := Permissions{AllowEmit: true}
	prepares := map[string]func(string, map[string]string, Permissions) (*BoundProgram, error){
		"standalone": PrepareBound, "cache": cache.Get,
	}
	for name, prepare := range prepares {
		t.Run(name, func(t *testing.T) {
			types := map[string]string{"input_x": "int"}
			p, err := prepare("let local = input_x; emit local;", types, grant)
			if err != nil {
				t.Fatal(err)
			}
			types["input_x"] = "string"
			types["input_y"] = "bool"
			x := "42"
			res, err := p.RunContext(context.Background(), map[string]Value{
				"input_x": {Type: "int", Int: &x},
			}, DefaultLimits(100))
			if err != nil || res.Values == nil || len(*res.Values) != 1 ||
				(*res.Values)[0].Int == nil || *(*res.Values)[0].Int != x {
				t.Fatal(res, err)
			}
		})
	}
}

func BenchmarkBoundCacheOwnedSchemaMiss(b *testing.B) {
	for _, count := range []int{1, 16} {
		b.Run(fmt.Sprint(count), func(b *testing.B) {
			var cache BoundCache
			grant := Permissions{AllowEmit: true}
			types := map[string]string{"input_x": "int"}
			for i := 1; i < count; i++ {
				types[fmt.Sprintf("input_other_%02d", i)] = "bool"
			}
			var programs [MaxCacheEntries + 1]string
			for i := range programs {
				programs[i] = fmt.Sprintf("emit input_x + %d;", i)
			}
			for _, code := range programs[:MaxCacheEntries] {
				if _, err := cache.Get(code, types, grant); err != nil {
					b.Fatal(err)
				}
			}
			b.ReportAllocs()
			b.ResetTimer()
			for i := 0; i < b.N; i++ {
				if _, err := cache.Get(programs[(i+MaxCacheEntries)%len(programs)], types, grant); err != nil {
					b.Fatal(err)
				}
			}
		})
	}
}
