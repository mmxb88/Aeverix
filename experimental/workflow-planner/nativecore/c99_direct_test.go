package core

import (
	"strings"
	"testing"
)

func TestDirectC99Generation(t *testing.T) {
	p := Permissions{AllowEmit: true}
	l := DefaultLimits(MaxSteps)
	for _, src := range []string{"", "let Québec=3; emit Québec;", "repeat 3 { emit choose(true,1,1/0); }", "emit false && (1/0==0);", "let x=1; if true { let y=2; emit x+y; }"} {
		a, e := GenerateDirectC99(src, l, p)
		if e != nil {
			t.Fatal(e)
		}
		b, e := GenerateDirectC99(src, l, p)
		if e != nil || a != b {
			t.Fatal("non-deterministic generation", e)
		}
		if strings.Contains(a, "Québec") || strings.Contains(a, "OP_TICK") || !strings.Contains(a, "int main(void)") {
			t.Fatal("unexpected emitted source")
		}
	}
	for _, src := range []string{`emit "x";`, `emit ints(1);`, `fn f(x:int):int=x; emit f(1);`, `emit abs(1);`, `emit 1+false;`, `emit 1`, `if false { emit "x"; }`} {
		if out, e := GenerateDirectC99(src, l, p); e == nil || out != "" {
			t.Fatalf("accepted %q", src)
		}
	}
	if out, e := GenerateDirectC99("if false { emit 1; }", l, Permissions{}); e == nil || out != "" {
		t.Fatal("authorization bypass")
	}
	if out, e := GenerateDirectC99("", DefaultLimits(0), p); e == nil || out != "" {
		t.Fatal("invalid fuel")
	}
}
