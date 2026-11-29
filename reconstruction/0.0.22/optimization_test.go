package core

import (
	"fmt"
	"go/token"
	"math"
	"math/rand"
	"strings"
	"sync"
	"testing"
)

func TestFastArithmeticOracle(t *testing.T) {
	ops := []token.Token{token.ADD, token.SUB, token.MUL, token.QUO, token.REM, token.EQL, token.NEQ, token.LSS, token.LEQ, token.GTR, token.GEQ, token.AND}
	vals := []int64{math.MinInt64, math.MinInt64 + 1, -3037000500, -2, -1, 0, 1, 2, 3037000500, math.MaxInt64 - 1, math.MaxInt64}
	check := func(op token.Token, x, y any) {
		t.Helper()
		a, e := binary(op, x, y)
		b, f := fastBinary(op, x, y)
		if a != b || (e == nil) != (f == nil) || (e != nil && e.Error() != f.Error()) {
			t.Fatalf("%v %v %v: %v %v vs %v %v", x, op, y, a, e, b, f)
		}
	}
	for _, op := range ops {
		for _, x := range vals {
			for _, y := range vals {
				check(op, x, y)
			}
		}
	}
	r := rand.New(rand.NewSource(404))
	for i := 0; i < 10000; i++ {
		x, y := int64(r.Uint64()), int64(r.Uint64())
		if i%2 == 0 {
			y = int64(r.Int31()) - 1<<20
		}
		for _, op := range ops {
			check(op, x, y)
		}
	}
	for _, op := range ops {
		for _, x := range []any{true, false, "abc", int64(1)} {
			for _, y := range []any{true, false, "abc", int64(1)} {
				check(op, x, y)
			}
		}
	}
}
func TestCacheBounds(t *testing.T) {
	var c Cache
	first, e := c.Get("emit 0;")
	if e != nil {
		t.Fatal(e)
	}
	for i := 1; i < MaxCacheEntries; i++ {
		if _, e = c.Get(fmt.Sprintf("emit %d;", i)); e != nil {
			t.Fatal(e)
		}
	}
	if p, e := c.Get("emit 0;"); p != first || e != nil {
		t.Fatal("miss")
	}
	if _, e = c.Get("emit 99;"); e != nil {
		t.Fatal(e)
	}
	if p, e := c.Get("emit 0;"); p != first || e != nil {
		t.Fatal("LRU not retained")
	}
	if c.Stats().Entries != MaxCacheEntries {
		t.Fatal(c.Stats())
	}
	for i := 0; i < 10; i++ {
		_, e = c.Get(fmt.Sprintf("emit %d; //", i) + strings.Repeat("a", 50000))
		if e != nil {
			t.Fatal(e)
		}
		s := c.Stats()
		if s.SourceBytes > MaxCacheSourceBytes || s.Instructions > MaxCacheInstructions {
			t.Fatal(s)
		}
	}
	before := c.Stats()
	if _, e = c.Get("invalid"); e == nil || c.Stats() != before {
		t.Fatal("invalid cached")
	}
	if _, e = c.Run("emit 22;", 0); e == nil || c.Stats() != before {
		t.Fatal("invalid budget cached")
	}
}
func TestCacheInstructionEviction(t *testing.T) {
	var c Cache
	for i := 0; i < 8; i++ {
		src := strings.Repeat("emit 1+2;", 1200) + fmt.Sprintf("emit %d;", i)
		if _, e := c.Get(src); e != nil {
			t.Fatal(e)
		}
		if s := c.Stats(); s.Instructions > MaxCacheInstructions {
			t.Fatal(s)
		}
	}
	if c.Stats().Entries >= 8 {
		t.Fatal("no instruction eviction")
	}
	before := c.Stats()
	src := strings.Repeat("emit 1+2;", 5000)
	if _, e := c.Get(src); e != nil {
		t.Fatal(e)
	}
	if c.Stats() != before {
		t.Fatal("large program retained")
	}
}
func TestCacheConcurrent(t *testing.T) {
	var c Cache
	var w sync.WaitGroup
	for i := 0; i < 32; i++ {
		w.Add(1)
		go func() {
			defer w.Done()
			for j := 0; j < 20; j++ {
				r, e := c.Run(benchSrc, 1000)
				if e != nil || r.Output != "479001600\n" {
					t.Errorf("%+v %v", r, e)
				}
				if r, e = c.Run(benchSrc, 1); e == nil || r != (Result{}) {
					t.Error("budget leak")
				}
			}
		}()
	}
	w.Wait()
	if c.Stats().Entries != 1 {
		t.Fatal(c.Stats())
	}
}
func BenchmarkCachedBytecode(b *testing.B) {
	var c Cache
	if _, e := c.Get(benchSrc); e != nil {
		b.Fatal(e)
	}
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if _, e := c.Run(benchSrc, 1000); e != nil {
			b.Fatal(e)
		}
	}
}
