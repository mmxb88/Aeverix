package core

import (
	"context"
	"errors"
	"math"
	"math/rand"
	"sync"
	"testing"
)

func TestNativeObjectAdaptiveGroupParity(t *testing.T) {
	rng := rand.New(rand.NewSource(1901))
	for _, typ := range []string{"int", "bool", "string"} {
		for trial := 0; trial < 150; trial++ {
			keys := make([]any, rng.Intn(65))
			values := make([]int64, len(keys))
			cardinality := []int{1, 7, 8, 16, 64}[trial%5]
			for i := range keys {
				n := rng.Intn(cardinality)
				switch typ {
				case "int":
					keys[i] = int64(n)
				case "bool":
					keys[i] = n%2 == 0
				case "string":
					keys[i] = string(rune(0x400+n))
				}
				values[i] = int64(rng.Intn(201)-100)
			}
			l := indexedGroupFixture(t, typ, keys, values)
			for _, sum := range [][]string{nil, {"v"}} {
				for _, allow := range []bool{false, true} {
					b1, _ := newNativeObjectBudget(4096, 1<<20)
					b2, _ := newNativeObjectBudget(4096, 1<<20)
					a, e := groupNativeObjectList(context.Background(), l, []string{"k"}, sum, b1, listFuel(10000))
					z, f := groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, sum, allow, b2, listFuel(10000))
					if e != nil || f != nil || *b1 != *b2 || a.schema.canonical != z.schema.canonical || a.nodes != z.nodes || a.bytes != z.bytes || len(a.items) != len(z.items) {
						t.Fatal(typ, trial, allow, e, f, b1, b2)
					}
					for j, row := range a.items {
						for _, field := range []string{"key", "count", "sum"} {
							x, xok := row.lookup(field)
							y, yok := z.items[j].lookup(field)
							if x != y || xok != yok {
								t.Fatal(typ, trial, allow, j, field, x, y)
							}
						}
					}
				}
			}
		}
	}
}

func adaptiveGroupRows(t testing.TB, n, distinct int) *nativeObjectList {
	t.Helper()
	keys := make([]any, n)
	values := make([]int64, n)
	for i := range keys {
		keys[i], values[i] = int64(i%distinct), 1
	}
	return indexedGroupFixture(t, "int", keys, values)
}

func TestNativeObjectAdaptiveGroupFuel(t *testing.T) {
	// Derived exact fuel: source reads, linear comparisons until promotion,
	// charged backfill, map probes and insertions, output build + validation.
	for _, tc := range []struct {
		n, distinct int
		allow bool
		fuel int
	}{
		{0, 1, true, 0},
		{4, 4, true, 18},
		{64, 1, true, 129},
		{15, 8, true, 87},
		{16, 8, true, 76},
		{64, 64, true, 340},
		{64, 64, false, 2208},
	} {
		l := adaptiveGroupRows(t, tc.n, tc.distinct)
		groups := min(tc.n, tc.distinct)
		nodes, bytes := 1+6*groups, 48*groups
		b, _ := newNativeObjectBudget(nodes, bytes)
		used := 0
		o, e := groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, nil, tc.allow, b, func() error { used++; return nil })
		if e != nil || used != tc.fuel || len(o.items) != groups || *b != (nativeObjectBudget{}) {
			t.Fatal(tc, used, o, b, e)
		}
		if tc.fuel > 0 {
			b, _ = newNativeObjectBudget(nodes, bytes)
			before := *b
			if o, e := groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, nil, tc.allow, b, listFuel(tc.fuel-1)); o != nil || e == nil || *b != before {
				t.Fatal(tc, o, b, e)
			}
		}
	}
}

func TestNativeObjectAdaptiveGroupAtomicAndCancellation(t *testing.T) {
	l := adaptiveGroupRows(t, 64, 64)
	for _, lim := range [][3]int{{384, 3072, 340}, {385, 3071, 340}, {385, 3072, 339}} {
		b, _ := newNativeObjectBudget(lim[0], lim[1])
		before := *b
		if o, e := groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, nil, true, b, listFuel(lim[2])); o != nil || e == nil || *b != before {
			t.Fatal(lim, o, b, e)
		}
	}
	// All 340 charged operations and four phase-boundary polls.
	for n := 1; n <= 344; n++ {
		b, _ := newNativeObjectBudget(385, 3072)
		before := *b
		ctx := &replacementPollContext{Context: context.Background(), remaining: n}
		if o, e := groupNativeObjectListAdaptive(ctx, l, []string{"k"}, nil, true, b, listFuel(340)); o != nil || !errors.Is(e, context.Canceled) || *b != before {
			t.Fatal(n, o, b, e)
		}
	}
	// Overflow after promotion must still reject, without partial debit.
	for _, values := range [][]int64{{math.MaxInt64, 1}, {math.MinInt64, -1}} {
		keys := make([]any, 17)
		nums := make([]int64, 17)
		for i := range keys {
			keys[i] = int64(i%8)
		}
		nums[0], nums[8] = values[0], values[1]
		l := indexedGroupFixture(t, "int", keys, nums)
		b, _ := newNativeObjectBudget(4096, 1<<20)
		before := *b
		if o, e := groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, []string{"v"}, true, b, listFuel(10000)); o != nil || e == nil || e.Error() != "integer overflow" || *b != before {
			t.Fatal(o, b, e)
		}
	}
}

func TestNativeObjectAdaptiveGroupConcurrent(t *testing.T) {
	l := adaptiveGroupRows(t, 64, 64)
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 20; j++ {
				b, _ := newNativeObjectBudget(385, 3072)
				o, e := groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, nil, true, b, listFuel(340))
				if e != nil || len(o.items) != 64 || *b != (nativeObjectBudget{}) {
					t.Error(o, b, e)
					return
				}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkNativeObjectAdaptiveGroup(b *testing.B) {
	for _, tc := range []struct{ name string; n, distinct int }{
		{"small", 4, 4}, {"one", 64, 1}, {"seven", 64, 7}, {"eight", 64, 8}, {"sixteen", 64, 16}, {"all", 64, 64},
	} {
		l := adaptiveGroupRows(b, tc.n, tc.distinct)
		for _, mode := range []string{"reference", "indexed", "adaptive", "index_disabled"} {
			b.Run(tc.name+"/"+mode, func(b *testing.B) {
				b.ReportAllocs()
				for i := 0; i < b.N; i++ {
					budget, _ := newNativeObjectBudget(4096, 1<<20)
					var o *nativeObjectList
					var e error
					switch mode {
					case "reference":
						o, e = groupNativeObjectList(context.Background(), l, []string{"k"}, []string{"v"}, budget, listFuel(10000))
					case "indexed":
						o, e = groupNativeObjectListIndexed(context.Background(), l, []string{"k"}, []string{"v"}, budget, listFuel(10000))
					default:
						o, e = groupNativeObjectListAdaptive(context.Background(), l, []string{"k"}, []string{"v"}, mode == "adaptive", budget, listFuel(10000))
					}
					if e != nil || len(o.items) != min(tc.n, tc.distinct) {
						b.Fatal(o, e)
					}
				}
			})
		}
	}
}
