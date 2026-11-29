package core

import (
	"reflect"
	"strings"
	"testing"
)

func TestStaticCheckAccept(t *testing.T) {
	cases := []struct {
		code      string
		vars, fns int
		emit      bool
	}{
		{``, 0, 0, false},
		{`let budget=100; let cost=12*3; assert cost<budget; emit budget-cost; emit "approved";`, 2, 0, true},
		{`assert false; emit 1/0;`, 0, 0, true},
		{`fn f(): int = f(); emit f();`, 0, 1, true},
		{`fn f(a:int): int = a+1; let x=f(1);`, 2, 1, false},
		{`fn unused():int = 1/0; fn f()->int {emit 1; return 2;}`, 0, 2, true},
		{`fn f(n:int)->int {if n<2 {return 1;} else {return n*f(n-1);}} emit f(5);`, 1, 1, true},
		{`fn f(n:int):bool = g(n); fn g(n:int):bool = n==1; emit f(1);`, 2, 2, true},
		{`if false {let x=1;} else {let x="a";} let x=true;`, 3, 0, false},
		{`emit false && (1/0==0);`, 0, 0, true},
		{`emit 9223372036854775807+1;`, 0, 0, true},
		{`fn f(s:string):string = s; emit f("x");`, 1, 1, true},
	}
	for _, c := range cases {
		t.Run(c.code, func(t *testing.T) {
			a, e := Check(c.code)
			if e != nil {
				t.Fatal(e)
			}
			p, e := Compile(c.code)
			if e != nil {
				t.Fatal(e)
			}
			n := len(p.main)
			for _, f := range p.funcs {
				n += len(f.code)
			}
			if a.Variables != c.vars || a.Functions != c.fns || a.Instructions != n || a.RequiredPermissions == nil || (len(a.RequiredPermissions) == 1) != c.emit {
				t.Fatal(a)
			}
			b, e := Check(c.code)
			if e != nil || !reflect.DeepEqual(a, b) {
				t.Fatal("nondeterministic", b, e)
			}
		})
	}
}
func TestStaticCheckReject(t *testing.T) {
	cases := []string{
		`if 1 {emit 2;}`, `assert 1;`, `if false {emit missing;}`, `emit true || missing;`,
		`if false {emit 1+"x";}`, `emit 1==true;`, `emit !1;`, `emit -false;`, `emit "a"+"b";`,
		`emit 1&&2;`, `emit "a"<"b";`, `emit 1<<2;`, `emit 1.5;`, `emit 9223372036854775808;`,
		`emit os.Exit(0);`, `emit readFile("x");`, `fn f(a:int):int = a; emit f();`,
		`fn f(a:int):int = a; emit f(false);`, `fn f():int = false;`,
		`fn f()->int {if true {return 1;}}`, `fn f()->int {return 1; emit missing;}`,
		`let x=1; fn f():int = x;`, `fn f():int = 1; fn f():int = 2;`,
		`let x=1; if false {let x=2;}`, `if true {let x=1;} emit x;`,
		`let assert=1;`, `fn f():int = 1; let f=1;`, `fn f(x:int,x:int):int = x;`,
		`fn f():float = 1;`, `fn f():int = ;`, `fn f():int = 1`,
		`if true {fn f():int = 1;}`, `return 1;`, strings.Repeat(" ", MaxBytes+1),
		strings.Repeat("if true {", 66) + strings.Repeat("}", 66), `emit ` + strings.Repeat("!", 70) + `true;`,
	}
	for i, src := range cases {
		if a, e := Check(src); e == nil || !reflect.DeepEqual(a, Analysis{}) {
			t.Fatalf("case %d accepted or partial analysis: %+v %v", i, a, e)
		}
	}
}
func TestHistoricalExpressionFunction(t *testing.T) {
	cases := []struct{ a, b, out string }{
		{`fn f(a:int,b:int):int = a*b+10; emit f(7,6);`, `fn f(a:int,b:int)->int {return a*b+10;} emit f(7,6);`, "52\n"},
		{`fn approved(amount:int):bool = amount>0; if approved(1) {emit "yes";}`, `fn approved(amount:int)->bool {return amount>0;} if approved(1) {emit "yes";}`, "yes\n"},
		{`fn f(n:int):int = f(n-1); emit f(1);`, `fn f(n:int)->int {return f(n-1);} emit f(1);`, ""},
	}
	for _, c := range cases {
		for budget := 1; budget <= 100; budget++ {
			a, e := Run(c.a, budget)
			b, f := Run(c.b, budget)
			d, g := RunBytecode(c.a, budget)
			if a != b || a != d || errText(e) != errText(f) || errText(e) != errText(g) {
				t.Fatal(budget, a, b, d, e, f, g)
			}
		}
		a, e := Run(c.a, 10000)
		if a.Output != c.out || (c.out == "" && e == nil) || (c.out != "" && e != nil) {
			t.Fatal(a, e)
		}
	}
}
func errText(e error) string {
	if e == nil {
		return ""
	}
	return e.Error()
}
