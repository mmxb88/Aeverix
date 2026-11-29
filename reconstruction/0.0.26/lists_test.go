package core

import (
	"strings"
	"sync"
	"testing"
)

func listSource(n int) string {
	return "ints(" + strings.TrimSuffix(strings.Repeat("1,", n), ",") + ")"
}
func TestListsHistorical(t *testing.T) {
	big := listSource(256)
	cases := []struct {
		src, out, err string
		strict        bool
	}{
		{`fn first(xs:ints):int=at(xs,0); let tasks=ints(10,20,30); emit first(tasks); emit count(tasks); emit tasks;`, "10\n3\n[10, 20, 30]\n", "", true},
		{`emit ints(); emit count(ints());`, "[]\n0\n", "", true},
		{`fn f(xs:ints):ints=xs; let xs=ints(1,2); let y=f(xs); emit y; emit xs;`, "[1, 2]\n[1, 2]\n", "", true},
		{`fn f(n:int):ints=choose(n<1,ints(7),f(n-1)); emit f(5);`, "[7]\n", "", true},
		{`emit choose(true,ints(4),ints(1/0));`, "[4]\n", "", true},
		{`emit ints(-9223372036854775807-1,9223372036854775807);`, "[-9223372036854775808, 9223372036854775807]\n", "", true},
		{`emit count(` + big + `);`, "256\n", "", true},
		{`emit ` + listSource(257) + `;`, "", "argument count mismatch", false},
		{`emit ints(true,1/0);`, "", "argument type mismatch", false},
		{`emit ints(ints(1));`, "", "argument type mismatch", false},
		{`emit at(1,1/0);`, "", "argument type mismatch", false},
		{`emit at(ints(1),false);`, "", "argument type mismatch", false},
		{`emit at(ints(1),-1);`, "", "list index out of bounds", true},
		{`emit at(ints(1),1);`, "", "list index out of bounds", true},
		{`emit at(ints(),0);`, "", "list index out of bounds", true},
		{`emit at(ints(1),9223372036854775807);`, "", "list index out of bounds", true},
		{`emit count(1);`, "", "argument type mismatch", false},
		{`emit count(ints(1),1);`, "", "argument count mismatch", false},
		{`emit ints(1)==ints(1);`, "", "unsupported expression or type", false},
		{`emit ints(1)!=1;`, "", "unsupported expression or type", false},
		{`emit ints(1)+2;`, "", "unsupported expression or type", false},
		{`let count=1;`, "", "reserved name", false},
		{`emit 9; emit at(ints(),0);`, "", "list index out of bounds", true},
		{`repeat 16 {let xs=` + big + `;} emit 42;`, "42\n", "", true},
		{`emit 9; repeat 16 {let xs=` + big + `;} emit ints(1);`, "", "list element budget exhausted", true},
		{`fn f():ints=` + big + `; repeat 16 {let xs=f();} emit f();`, "", "list element budget exhausted", true},
		{`let xs=` + big + `; repeat 40 {let ys=xs; assert count(ys)==256;} emit 42;`, "42\n", "", true},
		{`let xs=` + big + `; repeat 100 {emit xs;}`, "", "output limit", true},
	}
	for _, c := range cases {
		t.Run(c.src[:min(len(c.src), 55)], func(t *testing.T) {
			_, e := Check(c.src)
			if (e == nil) != c.strict {
				t.Fatalf("check %v", e)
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
					t.Fatalf("budget %d: %v %v vs %v %v", budget, a, e, b, f)
				}
				if e != nil && a != (Result{}) {
					t.Fatal("partial output")
				}
				if budget == MaxSteps && (a.Output != c.out || errText(e) != c.err) {
					t.Fatalf("got %v %v", a, e)
				}
			}
		})
	}
}
func TestListConcurrentQuota(t *testing.T) {
	p, e := Compile(`repeat 16 {let xs=` + listSource(256) + `;} emit 7;`)
	if e != nil {
		t.Fatal(e)
	}
	q, e := Compile(`repeat 17 {let xs=` + listSource(256) + `;}`)
	if e != nil {
		t.Fatal(e)
	}
	var wg sync.WaitGroup
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 10; j++ {
				a, e := p.Execute(MaxSteps)
				if e != nil || a.Output != "7\n" {
					t.Error(a, e)
				}
				a, e = q.Execute(MaxSteps)
				if errText(e) != "list element budget exhausted" || a != (Result{}) {
					t.Error(a, e)
				}
			}
		}()
	}
	wg.Wait()
}
