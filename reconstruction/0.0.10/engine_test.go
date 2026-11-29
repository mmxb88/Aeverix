package core

import (
	"strings"
	"testing"
)

func TestRun(t *testing.T) {
	for _, c := range []struct {
		name, src, out string
		budget         int
		fail           bool
	}{
		{"hello", `emit "hello";`, "hello\n", 100, false},
		{"decision", `let budget = 10; let cost = 2; if budget > cost { emit "approved"; } else { emit "rejected"; }`, "approved\n", 100, false},
		{"else", `if 2 > 3 { emit 1; } else { emit 2; }`, "2\n", 100, false},
		{"precedence", `emit 2+3*4;`, "14\n", 100, false},
		{"comparison", `emit 2<=3; emit 3!=2; emit 1==1;`, "true\ntrue\ntrue\n", 100, false},
		{"short circuit", `emit false && (1/0==0); emit true || missing;`, "false\ntrue\n", 100, false},
		{"scope", `if true { let x=2; } emit x;`, "", 100, true},
		{"duplicate", `let x=1; let x=2;`, "", 100, true},
		{"invalid if", `if 1 { emit 2; }`, "", 100, true},
		{"unknown", `emit missing;`, "", 100, true},
		{"division zero", `emit 1/0;`, "", 100, true},
		{"overflow", `emit 9223372036854775807+1;`, "", 100, true},
		{"underflow", `emit (-9223372036854775807-1)/(-1);`, "", 100, true},
		{"function call denied", `emit readFile("x");`, "", 100, true},
		{"statement denied", `while true { emit 1; }`, "", 100, true},
		{"budget", `emit 1+2;`, "", 2, true},
		{"source cap", strings.Repeat(" ", MaxBytes+1), "", 100, true},
		{"output cap", `let x="` + strings.Repeat("a", 30000) + `"; emit x; emit x; emit x;`, "", 100, true},
		{"malformed", `if true { emit 1;`, "", 100, true},
		{"atomic error", `emit 1; emit 1/0;`, "", 100, true},
		{"depth", strings.Repeat("if true { ", 66) + `emit 1;` + strings.Repeat("}", 66), "", 10000, true},
		{"invalid budget", `emit 1;`, "", 10001, true},
	} {
		t.Run(c.name, func(t *testing.T) {
			r, e := Run(c.src, c.budget)
			b, be := RunBytecode(c.src, c.budget)
			if b != r || (be == nil) != (e == nil) || (e != nil && be.Error() != e.Error()) {
				t.Fatalf("VM mismatch: ref=%+v %v vm=%+v %v", r, e, b, be)
			}
			if (e != nil) != c.fail || r.Output != c.out {
				t.Fatalf("result=%+v err=%v", r, e)
			}
		})
	}
}
