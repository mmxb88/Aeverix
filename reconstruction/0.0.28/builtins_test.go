package core

import "testing"

func TestHistoricalBuiltins(t *testing.T) {
	cases := []struct {
		src, out, err string
		strict        bool
	}{
		{`emit min(-3,7); emit max(-3,7); emit abs(-9); emit clamp(150,0,100); emit len("Québec");`, "-3\n7\n9\n100\n7\n", "", true},
		{`fn budget(requested:int,limit:int):int=clamp(requested,0,limit); emit budget(150,100);`, "100\n", "", true},
		{`fn factorial(n:int):int=choose(n<2,1,factorial(n-1)*n); emit factorial(5);`, "120\n", "", true},
		{`emit choose(true,42,1/0); emit choose(false,1/0,43);`, "42\n43\n", "", true},
		{`emit choose(false,true,choose(true,false,true)); emit choose(true,"a","b");`, "false\na\n", "", true},
		{`emit len("\xff\x00"); emit len("");`, "2\n0\n", "", true},
		{`emit clamp(-4,0,3); emit clamp(2,0,3); emit clamp(5,3,3);`, "0\n2\n3\n", "", true},
		{`emit min(-9223372036854775807-1,9223372036854775807); emit max(-9223372036854775807-1,9223372036854775807);`, "-9223372036854775808\n9223372036854775807\n", "", true},
		{`emit 1; emit abs(-9223372036854775807-1);`, "", "integer overflow", true},
		{`emit clamp(0,2,1);`, "", "invalid clamp bounds", true},
		{`emit choose(false,1,1/0);`, "", "division by zero", true},
		{`emit choose(1,2,3);`, "", "choose needs boolean", false},
		{`emit min(false,1/0);`, "", "argument type mismatch", false},
		{`emit len(1);`, "", "argument type mismatch", false},
		{`emit abs();`, "", "argument count mismatch", false},
		{`emit choose(true,1);`, "", "argument count mismatch", false},
		{`emit choose(true,1,missing);`, "1\n", "", false},
		{`emit choose(false,1,"x");`, "x\n", "", false},
		{`let min=1;`, "", "reserved name", false},
		{`emit max(1,2,3);`, "", "argument count mismatch", false},
		{`emit clamp(0,1,false);`, "", "argument type mismatch", false},
	}
	for _, c := range cases {
		t.Run(c.src, func(t *testing.T) {
			_, e := Check(c.src)
			if (e == nil) != c.strict {
				t.Fatalf("static: %v", e)
			}
			a, e := Run(c.src, MaxSteps)
			b, f := RunBytecode(c.src, MaxSteps)
			if a != b || errText(e) != errText(f) || a.Output != c.out || errText(e) != c.err {
				t.Fatalf("%+v %v %+v %v", a, e, b, f)
			}
			for budget := 1; budget <= 128; budget++ {
				a, e := Run(c.src, budget)
				b, f := RunBytecode(c.src, budget)
				if a != b || errText(e) != errText(f) {
					t.Fatalf("budget %d: %+v %v %+v %v", budget, a, e, b, f)
				}
			}
		})
	}
}
func TestBuiltinReservedNames(t *testing.T) {
	for _, n := range []string{"choose", "min", "max", "abs", "clamp", "len"} {
		for _, s := range []string{"fn " + n + "():int = 1;", "fn f(" + n + ":int):int = 1;"} {
			if _, e := Check(s); e == nil {
				t.Fatal(s)
			}
			if _, e := Run(s, MaxSteps); e == nil {
				t.Fatal(s)
			}
			if _, e := Compile(s); e == nil {
				t.Fatal(s)
			}
		}
	}
}
