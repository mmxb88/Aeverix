package core

import (
	"strings"
	"sync"
	"testing"
)

func TestRepeatHistorical(t *testing.T) {
	cases := []struct {
		src, out, err string
		strict        bool
	}{
		{`let tasks=3; repeat tasks {emit "Task completed";}`, "Task completed\nTask completed\nTask completed\n", "", true},
		{`repeat 2 {let x=3; repeat x {emit x;}}`, "3\n3\n3\n3\n3\n3\n", "", true},
		{`repeat 0 {emit 1/0;} emit 7;`, "7\n", "", true},
		{`repeat 0 {emit missing;} emit 7;`, "7\n", "", false},
		{`fn iterations()->int {emit 9;return 2;} repeat iterations() {emit 1;}`, "9\n1\n1\n", "", true},
		{`fn f()->int {repeat 3 {repeat 2 {return 8;}} return 0;} emit f();`, "8\n", "", true},
		{`fn f()->int {repeat 0 {return 8;}} emit f();`, "", "missing return", false},
		{`repeat true {}`, "", "repeat needs integer", false},
		{`repeat "1" {}`, "", "repeat needs integer", false},
		{`repeat -1 {}`, "", "repeat count limit", true},
		{`repeat 10001 {}`, "", "repeat count limit", true},
		{`repeat 9223372036854775807 {}`, "", "repeat count limit", true},
		{`repeat 10000 {}`, "", "instruction budget exhausted", true},
		{`repeat 9998 {}`, "", "", true},
		{`repeat 100 {repeat 100 {}}`, "", "instruction budget exhausted", true},
		{`emit 1; repeat 2 {emit 2; assert false;}`, "", "assertion failed", true},
		{`repeat 2 {let x=3;} emit x;`, "", "undefined x", false},
		{`let x=1; repeat 2 {let x=2;}`, "", "duplicate name", false},
		{`repeat 2 {if true {emit 4;} else {emit 5;}}`, "4\n4\n", "", true},
		{`let repeat=1;`, "", "reserved name", false},
		{`repeat 3 {repeat 2 {let x=1;}} repeat 2 {emit 6;}`, "6\n6\n", "", true},
		{`let x="` + strings.Repeat("a", 1000) + `"; repeat 100 {emit x;}`, "", "output limit", true},
	}
	for _, c := range cases {
		t.Run(c.src[:min(65, len(c.src))], func(t *testing.T) {
			_, e := Check(c.src)
			if (e == nil) != c.strict {
				t.Fatalf("check: %v", e)
			}
			p, e := Compile(c.src)
			if e != nil {
				t.Fatal(e)
			}
			for _, budget := range append(func() []int {
				b := make([]int, 128)
				for i := range b {
					b[i] = i + 1
				}
				return b
			}(), MaxSteps) {
				a, e := Run(c.src, budget)
				b, f := p.Execute(budget)
				if a != b || errText(e) != errText(f) {
					t.Fatalf("budget %d: %+v %v != %+v %v", budget, a, e, b, f)
				}
				if e != nil && a != (Result{}) {
					t.Fatal("partial result")
				}
				if budget == MaxSteps && (a.Output != c.out || errText(e) != c.err) {
					t.Fatalf("got %+v %v", a, e)
				}
			}
		})
	}
}
func TestRepeatFuelAndPermission(t *testing.T) {
	for _, f := range []func(string, int) (Result, error){Run, RunBytecode} {
		for _, s := range []struct {
			src   string
			steps int
		}{{`repeat 0 {}`, 2}, {`repeat 3 {}`, 5}, {`repeat 2 {repeat 3 {}}`, 14}} {
			r, e := f(s.src, s.steps)
			if e != nil || r.Steps != s.steps {
				t.Fatalf("%s: %+v %v", s.src, r, e)
			}
			r, e = f(s.src, s.steps-1)
			if errText(e) != "instruction budget exhausted" || r != (Result{}) {
				t.Fatal(s.src, r, e)
			}
		}
	}
	for _, s := range []string{`repeat 0 {emit 1;}`, `fn f()->int {repeat 0 {emit 1;} return 2;}`} {
		if Authorize(s, Permissions{}) != ErrPermission {
			t.Fatal(s)
		}
		if Authorize(s, Permissions{AllowEmit: true}) != nil {
			t.Fatal(s)
		}
	}
	for _, s := range []string{`repeat {}`, `repeat 1 {`, `repeat 1 {} else {}`, `fn repeat():int=1;`, `fn f(repeat:int):int=1;`} {
		if _, e := Compile(s); e == nil {
			t.Fatal(s)
		}
	}
	// Deep nesting is bounded by parser and executes with independent counters.
	src := strings.Repeat("repeat 1 {", 64) + strings.Repeat("}", 64)
	for _, f := range []func(string, int) (Result, error){Run, RunBytecode} {
		if _, e := f(src, 10000); e != nil {
			t.Fatal(e)
		}
		if _, e := f("repeat 1 {"+src+"}", 10000); e == nil {
			t.Fatal("depth bypass")
		}
	}
}
func TestRepeatConcurrent(t *testing.T) {
	p, e := Compile(`repeat 3 {repeat 2 {emit 1;}}`)
	if e != nil {
		t.Fatal(e)
	}
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 10; j++ {
				r, e := p.Execute(100)
				if e != nil || r.Output != "1\n1\n1\n1\n1\n1\n" {
					t.Errorf("%+v %v", r, e)
				}
				r, e = p.Execute(4)
				if e == nil || r != (Result{}) {
					t.Error("budget isolation")
				}
			}
		}()
	}
	wg.Wait()
}
