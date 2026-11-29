package core

import (
	"fmt"
	"math/rand"
	"sync"
	"testing"
)

func equalExecution(t *testing.T, src string, budget int) {
	t.Helper()
	a, e := Run(src, budget)
	b, f := RunBytecode(src, budget)
	if a != b || (e == nil) != (f == nil) || (e != nil && e.Error() != f.Error()) {
		t.Fatalf("budget=%d src=%s ref=%+v %v vm=%+v %v", budget, src, a, e, b, f)
	}
}
func TestBytecodeDifferential(t *testing.T) {
	r := rand.New(rand.NewSource(312))
	var expr func(int) string
	expr = func(d int) string {
		if d == 0 {
			return fmt.Sprint(r.Intn(21) - 10)
		}
		ops := []string{"+", "-", "*", "/", "%"}
		return "(" + expr(d-1) + ops[r.Intn(len(ops))] + expr(d-1) + ")"
	}
	for i := 0; i < 300; i++ {
		src := fmt.Sprintf("let a=%s; if a>0 {emit a;} else {emit -a;}", expr(3))
		equalExecution(t, src, 100)
		equalExecution(t, src, 1+r.Intn(40))
	}
}
func TestBytecodeBudgetBoundaries(t *testing.T) {
	src := `fn f(n:int)->int { if n<=1 {return 1;} return n*f(n-1); } emit f(8);`
	for n := 1; n <= 200; n++ {
		equalExecution(t, src, n)
	}
}
func TestBytecodeConcurrentReuse(t *testing.T) {
	p, e := Compile(`fn f(n:int)->int {if n<=1 {return 1;} return n*f(n-1);} emit f(8);`)
	if e != nil {
		t.Fatal(e)
	}
	want, e := p.Execute(1000)
	if e != nil || want.Output != "40320\n" {
		t.Fatal(want, e)
	}
	var w sync.WaitGroup
	for i := 0; i < 32; i++ {
		w.Add(1)
		go func() {
			defer w.Done()
			for j := 0; j < 20; j++ {
				got, e := p.Execute(1000)
				if e != nil || got != want {
					t.Errorf("reuse: %+v %v", got, e)
				}
				got, e = p.Execute(1)
				if e == nil || got != (Result{}) {
					t.Error("failed call leaked state")
				}
			}
		}()
	}
	w.Wait()
}
func TestBytecodeEdgeCases(t *testing.T) {
	for _, src := range []string{`if false { emit unknown(); } emit 1;`, `emit false && unknown();`, `fn f(a:int,b:int)->int {return a+b;} emit f(false,1/0);`, `emit false && (1/0==0);`, `fn f(a:int)->int {return a;} emit f(f(f(2)));`, `emit 1==true;`, `emit true || (os.Exit(0)==1);`, `fn f()->int { if true {let x=2; return x;} } emit f();`} {
		equalExecution(t, src, 1000)
	}
	var p Program
	if _, e := p.Execute(100); e == nil {
		t.Fatal("zero accepted")
	}
	if _, e := (*Program)(nil).Execute(100); e == nil {
		t.Fatal("nil accepted")
	}
}

const benchSrc = `fn fact(n:int)->int {if n<=1 {return 1;} return n*fact(n-1);} emit fact(12);`

func BenchmarkReference(b *testing.B) {
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		if _, e := Run(benchSrc, 1000); e != nil {
			b.Fatal(e)
		}
	}
}
func BenchmarkBytecodeEndToEnd(b *testing.B) {
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		if _, e := RunBytecode(benchSrc, 1000); e != nil {
			b.Fatal(e)
		}
	}
}
func BenchmarkBytecodeReuse(b *testing.B) {
	p, e := Compile(benchSrc)
	if e != nil {
		b.Fatal(e)
	}
	b.ResetTimer()
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		if _, e := p.Execute(1000); e != nil {
			b.Fatal(e)
		}
	}
}
