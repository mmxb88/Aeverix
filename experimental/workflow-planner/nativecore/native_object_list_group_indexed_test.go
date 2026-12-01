package core

import (
	"context"
	"errors"
	"math"
	"math/rand"
	"sync"
	"testing"
)

func indexedGroupFixture(t testing.TB, typ string, keys []any, values []int64) *nativeObjectList {
	t.Helper()
	s, err := newNativeObjectSchema([]nativeObjectSchemaField{{"k", typ, nil}, {"v", "int", nil}})
	if err != nil {
		t.Fatal(err)
	}
	var rows []*nativeObject
	for i, k := range keys {
		o, e := newNativeObject([]nativeObjectField{{"k", k}, {"v", values[i]}})
		if e != nil {
			t.Fatal(e)
		}
		rows = append(rows, o)
	}
	b, _ := newNativeObjectBudget(4096, 1<<20)
	l, e := newNativeObjectList(context.Background(), s, rows, b, listFuel(len(rows)))
	if e != nil {
		t.Fatal(e)
	}
	return l
}

func TestNativeObjectIndexedGroupParity(t *testing.T) {
	rng := rand.New(rand.NewSource(901))
	for _, typ := range []string{"int", "bool", "string"} {
		for i := 0; i < 150; i++ {
			keys := make([]any, rng.Intn(65))
			vals := make([]int64, len(keys))
			for j := range keys {
				n := rng.Intn(7)
				switch typ {
				case "int":
					keys[j] = int64(n)
				case "bool":
					keys[j] = n%2 == 0
				case "string":
					keys[j] = []string{"", "a", "é", "界", "a\x00", "z", "aa"}[n]
				}
				vals[j] = int64(rng.Intn(201) - 100)
			}
			l := indexedGroupFixture(t, typ, keys, vals)
			for _, sum := range [][]string{nil, {"v"}} {
				b1, _ := newNativeObjectBudget(4096, 1<<20)
				b2, _ := newNativeObjectBudget(4096, 1<<20)
				a, e := groupNativeObjectList(context.Background(), l, []string{"k"}, sum, b1, listFuel(10000))
				z, f := groupNativeObjectListIndexed(context.Background(), l, []string{"k"}, sum, b2, listFuel(10000))
				if e != nil || f != nil || *b1 != *b2 || a.schema.canonical != z.schema.canonical || a.nodes != z.nodes || a.bytes != z.bytes || len(a.items) != len(z.items) {
					t.Fatal(typ, i, a, z, e, f, b1, b2)
				}
				for j, row := range a.items {
					for _, field := range []string{"key", "count", "sum"} {
						x, xok := row.lookup(field)
						y, yok := z.items[j].lookup(field)
						if x != y || xok != yok {
							t.Fatal(typ, i, j, field, x, y)
						}
					}
				}
			}
		}
	}
}

func TestNativeObjectIndexedGroupFuelAndBounds(t *testing.T) {
	keys := make([]any, 64)
	vals := make([]int64, 64)
	for i := range keys {
		keys[i] = int64(i)
		vals[i] = 1
	}
	l := indexedGroupFixture(t, "int", keys, vals)
	for _, tc := range []struct {
		sum          []string
		nodes, bytes int
	}{{nil, 385, 3072}, {[]string{"v"}, 513, 4480}} {
		b, _ := newNativeObjectBudget(tc.nodes, tc.bytes)
		o, e := groupNativeObjectListIndexed(context.Background(), l, []string{"k"}, tc.sum, b, listFuel(256))
		if e != nil || len(o.items) != 64 || *b != (nativeObjectBudget{}) {
			t.Fatal(tc, o, b, e)
		}
		for _, lim := range [][3]int{{tc.nodes - 1, tc.bytes, 256}, {tc.nodes, tc.bytes - 1, 256}, {tc.nodes, tc.bytes, 255}} {
			b, _ := newNativeObjectBudget(lim[0], lim[1])
			before := *b
			if o, e := groupNativeObjectListIndexed(context.Background(), l, []string{"k"}, tc.sum, b, listFuel(lim[2])); o != nil || e == nil || *b != before {
				t.Fatal(lim, o, b, e)
			}
		}
	}
}

func TestNativeObjectIndexedGroupOverflowAndCancellation(t *testing.T) {
	for _, values := range [][]int64{{math.MaxInt64, 1, -1}, {math.MinInt64, -1, 1}} {
		l := indexedGroupFixture(t, "bool", []any{true, true, true}, values)
		b, _ := newNativeObjectBudget(100, 1000)
		before := *b
		if o, e := groupNativeObjectListIndexed(context.Background(), l, []string{"k"}, []string{"v"}, b, listFuel(100)); o != nil || e == nil || e.Error() != "integer overflow" || *b != before {
			t.Fatal(o, b, e)
		}
	}
	l := projectFixture(t)
	for n := 1; n <= 14; n++ {
		b, _ := newNativeObjectBudget(17, 140)
		before := *b
		ctx := &replacementPollContext{Context: context.Background(), remaining: n}
		if o, e := groupNativeObjectListIndexed(ctx, l, []string{"a", "n"}, []string{"b", "n"}, b, listFuel(10)); o != nil || !errors.Is(e, context.Canceled) || *b != before {
			t.Fatal(n, o, b, e)
		}
	}
}

func TestNativeObjectIndexedGroupConcurrent(t *testing.T) {
	l := projectFixture(t)
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 20; j++ {
				b, _ := newNativeObjectBudget(17, 140)
				o, e := groupNativeObjectListIndexed(context.Background(), l, []string{"a", "n"}, []string{"b", "n"}, b, listFuel(10))
				if e != nil || len(o.items) != 2 || *b != (nativeObjectBudget{}) {
					t.Error(o, b, e)
					return
				}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkNativeObjectIndexedGroup(b *testing.B) {
	for _, size := range []int{4, 64} {
		for _, distinct := range []bool{false, true} {
			keys := make([]any, size)
			vals := make([]int64, size)
			for i := range keys {
				n := 0
				if distinct {
					n = i
				}
				keys[i] = int64(n)
				vals[i] = 1
			}
			l := indexedGroupFixture(b, "int", keys, vals)
			name := "same"
			groups := 1
			if distinct {
				name = "distinct"
				groups = size
			}
			prefix := "small"
			if size == 64 {
				prefix = "large"
			}
			for _, tc := range []struct {
				name string
				run  func(context.Context, *nativeObjectList, []string, []string, *nativeObjectBudget, func() error) (*nativeObjectList, error)
			}{{"reference", groupNativeObjectList}, {"indexed", groupNativeObjectListIndexed}} {
				b.Run(prefix+"/"+name+"/"+tc.name, func(b *testing.B) {
					b.ReportAllocs()
					for i := 0; i < b.N; i++ {
						budget, _ := newNativeObjectBudget(4096, 1<<20)
						o, e := tc.run(context.Background(), l, []string{"k"}, []string{"v"}, budget, listFuel(10000))
						if e != nil || len(o.items) != groups {
							b.Fatal(o, e)
						}
					}
				})
			}
		}
	}
}
