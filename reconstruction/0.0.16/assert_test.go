package core

import (
	"os"
	"testing"
)

func TestAssertHistorical(t *testing.T) {
	src, err := os.ReadFile("examples/original-alpha.aev")
	if err != nil {
		t.Fatal(err)
	}
	cases := []struct{ src, out, err string }{
		{string(src), "64\napproved\n", ""},
		{`assert true;`, "", ""},
		{`emit 1; assert false; emit 2;`, "", "assertion failed"},
		{`assert 1;`, "", "assert needs boolean"},
		{`assert "true";`, "", "assert needs boolean"},
		{`assert missing;`, "", "undefined missing"},
		{`assert 1/0==0;`, "", "division by zero"},
		{`assert true || missing;`, "", ""},
		{`if false {assert false;} emit 3;`, "3\n", ""},
		{`fn f(n:int)->int {assert n>0; return n;} emit f(3);`, "3\n", ""},
		{`fn f(n:int)->int {assert n>0; return n;} emit f(0);`, "", "assertion failed"},
		{`let assert=1;`, "", "reserved name"},
	}
	for _, c := range cases {
		a, e := Run(c.src, 1000)
		b, f := RunBytecode(c.src, 1000)
		estr := func(e error) string {
			if e != nil {
				return e.Error()
			}
			return ""
		}
		if a != b || estr(e) != estr(f) || a.Output != c.out || estr(e) != c.err {
			t.Fatalf("%q: %+v %v / %+v %v", c.src, a, e, b, f)
		}
		for budget := 1; budget <= 40; budget++ {
			a, e := Run(c.src, budget)
			b, f := RunBytecode(c.src, budget)
			if a != b || estr(e) != estr(f) {
				t.Fatalf("budget %d %q: %+v %v / %+v %v", budget, c.src, a, e, b, f)
			}
			if e != nil && a != (Result{}) {
				t.Fatal("partial result")
			}
		}
	}
	for _, s := range []string{"assert ;", "assert true", "fn assert()->int {return 1;}", "fn f(assert:int)->int {return 1;}"} {
		if _, e := Run(s, 100); e == nil {
			t.Fatal(s)
		}
		if _, e := Compile(s); e == nil {
			t.Fatal(s)
		}
	}
}
