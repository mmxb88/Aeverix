package core

import (
	"strings"
	"testing"
)

func TestTypedFunctions(t *testing.T) {
	cases := []struct {
		name, src, out, err string
		budget              int
	}{
		{"sum", `fn add(a:int,b:int)->int { return a+b; } emit add(3,4);`, "7\n", "", 100},
		{"forward", `emit f(); fn f()->string { return "ok"; }`, "ok\n", "", 100},
		{"bool", `fn approved(n:int)->bool { return n>0; } if approved(1) { emit "yes"; }`, "yes\n", "", 100},
		{"factorial", `fn fact(n:int)->int { if n<=1 { return 1; } return n*fact(n-1); } emit fact(6);`, "720\n", "", 1000},
		{"mutual recursion", `fn even(n:int)->bool { if n==0 { return true; } return odd(n-1); } fn odd(n:int)->bool { if n==0 { return false; } return even(n-1); } emit even(8);`, "true\n", "", 1000},
		{"return exits", `fn f()->int { if true { return 8; } emit 99; return 2; } emit f();`, "8\n", "", 100},
		{"arguments evaluated", `fn add(a:int,b:int)->int { return a+b; } emit add(add(1,2),add(3,4));`, "10\n", "", 100},
		{"argument type", `fn f(a:int)->int { return a; } emit f(true);`, "", "argument type mismatch", 100},
		{"return type", `fn f()->int { return "x"; } emit f();`, "", "return type mismatch", 100},
		{"arity", `fn f(a:int)->int { return a; } emit f();`, "", "argument count mismatch", 100},
		{"missing return", `fn f()->int { let x=1; } emit f();`, "", "missing return", 100},
		{"globals isolated", `let secret=42; fn f()->int { return secret; } emit f();`, "", "undefined secret", 100},
		{"duplicate function", `fn f()->int { return 1; } fn f()->int { return 2; }`, "", "duplicate function", 100},
		{"duplicate parameter", `fn f(a:int,a:int)->int { return a; }`, "", "duplicate parameter", 100},
		{"unknown type", `fn f(a:float)->int { return 1; }`, "", "unsupported type", 100},
		{"nested function", `if true { fn f()->int { return 1; } }`, "", "function must be top-level", 100},
		{"return outside", `if false { return 1; }`, "", "return outside function", 100},
		{"recursive depth", `fn f()->int { return f(); } emit f();`, "", "call depth limit", 10000},
		{"recursive budget", `fn f()->int { return f(); } emit f();`, "", "instruction budget exhausted", 10},
		{"atomic error", `fn f()->int { emit 1; return 1/0; } emit f();`, "", "division by zero", 100},
		{"host blocked", `fn f()->int { return os.Exit(0); } emit f();`, "", "only named local functions", 100},
		{"unregistered host", `emit readFile("private");`, "", "unknown local function", 100},
		{"reserved name", `fn true()->bool { return true; }`, "", "invalid identifier", 100},
		{"trailing comma", `fn f(a:int,)->int { return a; }`, "", "trailing comma", 100},
		{"function collision", `fn f()->int { return 1; } let f=2;`, "", "reserved name", 100},
		{"parameter cap", `fn f(` + strings.TrimSuffix(strings.Repeat("a:int,", 17), ",") + `)->int { return 1; }`, "", "duplicate parameter", 100},
	}
	// Use distinct names to actually exercise the parameter limit.
	var ps []string
	for _, x := range "abcdefghijklmnopq" {
		ps = append(ps, string(x)+":int")
	}
	cases[len(cases)-1].src = `fn f(` + strings.Join(ps, ",") + `)->int { return 1; }`
	cases[len(cases)-1].err = "parameter limit"
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			r, e := Run(c.src, c.budget)
			b, be := RunBytecode(c.src, c.budget)
			if b != r || (be == nil) != (e == nil) || (e != nil && be.Error() != e.Error()) {
				t.Fatalf("VM mismatch: ref=%+v %v vm=%+v %v", r, e, b, be)
			}
			if r.Output != c.out || (c.err == "" && e != nil) || (c.err != "" && (e == nil || !strings.Contains(e.Error(), c.err))) {
				t.Fatalf("result=%+v err=%v expected=%q", r, e, c.err)
			}
			if e != nil && r.Steps != 0 {
				t.Fatal("failed execution leaked partial result")
			}
		})
	}
}
