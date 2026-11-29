package core

import (
	"context"
	"errors"
	"reflect"
	"strings"
	"sync"
	"testing"
)

func TestEnginePlan(t *testing.T) {
	ctx := context.Background()
	l := DefaultLimits(MaxSteps)
	allow := Permissions{AllowEmit: true}
	for _, x := range []struct {
		src, engine, reason string
		count               int
	}{
		{"", "reference", "small_program", 0},
		{"emit 6*7;", "reference", "small_program", 1},
		{`emit "repeat fn"; // repeat`, "reference", "small_program", 1},
		{"if false { repeat 0 {} }", "bytecode", "repeat", 2},
		{"fn f(x:int):int = x; emit f(3);", "bytecode", "function", 3},
		{strings.Repeat("assert true;", 31), "reference", "small_program", 31},
		{strings.Repeat("assert true;", 32), "bytecode", "statement_threshold", 32},
	} {
		p, e := PlanEngine(ctx, x.src, l, allow)
		if e != nil || p != (EnginePlan{"aevrix.plan.v1", x.engine, x.reason, x.count}) {
			t.Fatalf("%+v: %+v %v", x, p, e)
		}
	}
	for _, src := range []string{"if false { emit 1; }", "fn f() -> int {emit 1;return 2;}"} {
		if p, e := PlanEngine(ctx, src, l, Permissions{}); !errors.Is(e, ErrPermission) || p != (EnginePlan{}) {
			t.Fatal(p, e)
		}
	}
	for _, src := range []string{"emit +;", strings.Repeat(" ", MaxBytes+1)} {
		if p, e := PlanEngine(ctx, src, l, allow); e == nil || p != (EnginePlan{}) {
			t.Fatal(p, e)
		}
	}
	if _, e := PlanEngine(ctx, "", DefaultLimits(0), allow); e == nil {
		t.Fatal("invalid fuel")
	}
	canceled, cancel := context.WithCancel(ctx)
	cancel()
	if _, e := PlanEngine(canceled, "", l, allow); !errors.Is(e, context.Canceled) {
		t.Fatal(e)
	}
}

func TestAutoParity(t *testing.T) {
	ctx := context.Background()
	allow := Permissions{AllowEmit: true}
	var cache Cache
	sources := []string{"", "emit 42;", `emit "é"; emit "\xff";`, "emit ints(); emit ints(10,-20);", "repeat 3 {emit 2+3;}", "fn f(n:int):int = choose(n<2,1,n*f(n-1)); emit f(5);", "emit 9; assert false;", "repeat 10000 {}", "emit choose(true,42,1/0);", "if false {emit 1/0;} emit 8;", "repeat 2 {emit 1/0;}", strings.Repeat("assert true;", 32), "emit 9223372036854775807+1;", "emit 1+;"}
	for _, src := range sources {
		for _, fuel := range []int{1, 3, 10, 100, MaxSteps} {
			l := DefaultLimits(fuel)
			a, ae := RunAutoContext(ctx, src, l, allow, &cache)
			for _, engine := range []string{"reference", "bytecode"} {
				var b Result
				var be error
				if engine == "reference" {
					b, be = RunContext(ctx, src, l)
				} else {
					b, be = RunBytecodeContext(ctx, src, l)
				}
				if a != b || (ae == nil) != (be == nil) {
					t.Fatalf("text %q/%d %s: %+v %v %+v %v", src, fuel, engine, a, ae, b, be)
				}
				ar, err := RunStructuredContext(ctx, src, l, allow, "auto")
				br, berr := RunStructuredContext(ctx, src, l, allow, engine)
				if !reflect.DeepEqual(ar, br) || (err == nil) != (berr == nil) {
					t.Fatalf("structured %q/%d %s: %+v %v %+v %v", src, fuel, engine, ar, err, br, berr)
				}
				at, te := RunTraceContext(ctx, src, l, allow, "auto")
				bt, bte := RunTraceContext(ctx, src, l, allow, engine)
				if !reflect.DeepEqual(at, bt) || (te == nil) != (bte == nil) {
					t.Fatalf("trace %q/%d %s: %+v %v %+v %v", src, fuel, engine, at, te, bt, bte)
				}
			}
		}
	}
}

func TestAutoCachePolicyConcurrency(t *testing.T) {
	var c Cache
	ctx := context.Background()
	allow := Permissions{AllowEmit: true}
	l := DefaultLimits(MaxSteps)
	src := "repeat 3 {emit 42;}"
	if _, e := RunAutoContext(ctx, "emit 1;", l, allow, &c); e != nil || c.Stats().Entries != 0 {
		t.Fatal(e, c.Stats())
	}
	var w sync.WaitGroup
	for i := 0; i < 64; i++ {
		w.Add(1)
		go func() {
			defer w.Done()
			r, e := RunAutoContext(ctx, src, l, allow, &c)
			if e != nil || r.Output != "42\n42\n42\n" {
				t.Error(r, e)
			}
			r, e = RunAutoContext(ctx, src, l, Permissions{}, &c)
			if !errors.Is(e, ErrPermission) || r != (Result{}) {
				t.Error(r, e)
			}
		}()
	}
	w.Wait()
	if c.Stats().Entries != 1 {
		t.Fatal(c.Stats())
	}
	for _, lim := range []Limits{{1, MaxBytes, MaxListElements}, {MaxSteps, 0, MaxListElements}, {MaxSteps, MaxBytes, 0}} {
		code := src
		if lim.ListElements == 0 {
			code = "repeat 1 {emit ints(1);}"
		}
		if r, e := RunAutoContext(ctx, code, lim, allow, &c); e == nil || r != (Result{}) {
			t.Fatal(r, e)
		}
	}
	canceled, cancel := context.WithCancel(ctx)
	cancel()
	if r, e := RunAutoContext(canceled, src, l, allow, &c); !errors.Is(e, context.Canceled) || r != (Result{}) {
		t.Fatal(r, e)
	}
}
