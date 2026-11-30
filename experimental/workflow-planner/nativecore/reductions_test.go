package core

import (
	"context"
	"reflect"
	"testing"
)

func TestListReductionsParity(t *testing.T) {
	cases := []struct {
		src, out, err string
		strict        bool
	}{
		{`let xs=ints(6,7,-3); emit list_sum(xs); emit list_min(xs); emit list_max(xs);`, "10\n-3\n7\n", "", true},
		{`emit list_sum(ints());`, "0\n", "", true},
		{`emit list_min(ints());`, "", "empty list reduction", true},
		{`emit list_max(ints());`, "", "empty list reduction", true},
		{`emit 1; emit list_sum(ints(9223372036854775807,1,-1));`, "", "integer overflow", true},
		{`emit list_sum(ints(-9223372036854775807-1,-1));`, "", "integer overflow", true},
		{`fn f(xs:ints)->int {return list_sum(xs);} emit f(ints(5,7));`, "12\n", "", true},
		{`emit list_sum(1);`, "", "argument type mismatch", false},
		{`emit list_max(ints(1),2);`, "", "argument count mismatch", false},
	}
	for _, c := range cases {
		t.Run(c.src, func(t *testing.T) {
			_, e := Check(c.src)
			if (e == nil) != c.strict {
				t.Fatal(e)
			}
			a, e := Run(c.src, MaxSteps)
			b, f := RunBytecode(c.src, MaxSteps)
			if a != b || errText(e) != errText(f) || a.Output != c.out || errText(e) != c.err {
				t.Fatal(a, e, b, f)
			}
			for fuel := 1; fuel <= 64; fuel++ {
				a, e := Run(c.src, fuel)
				b, f := RunBytecode(c.src, fuel)
				if a != b || errText(e) != errText(f) {
					t.Fatal(fuel, a, e, b, f)
				}
			}
		})
	}
}
func TestListReductionNativeInputs(t *testing.T) {
	xs := []string{"6", "7", "-3"}
	inputs := map[string]Value{"input_x": {Type: "ints", Ints: &xs}}
	p := Permissions{AllowEmit: true}
	ctx := context.Background()
	r, e := RunBoundContext(ctx, "emit list_sum(input_x);", inputs, DefaultLimits(7), p)
	if e != nil || r.Steps != 7 || r.Values == nil || *(*r.Values)[0].Int != "10" {
		t.Fatal(r, e)
	}
	r, e = RunBoundContext(ctx, "emit list_sum(input_x);", inputs, DefaultLimits(6), p)
	if e == nil || r.Values != nil || r.Steps != 0 {
		t.Fatal(r, e)
	}
}
func TestListReductionTrace(t *testing.T) {
	src := "emit list_sum(ints(2,3));"
	p := Permissions{AllowEmit: true}
	ctx := context.Background()
	a, e := RunTraceContext(ctx, src, DefaultLimits(100), p, "reference")
	b, f := RunTraceContext(ctx, src, DefaultLimits(100), p, "bytecode")
	if e != nil || f != nil || !reflect.DeepEqual(a, b) {
		t.Fatal(a, e, b, f)
	}
	n := 0
	for _, event := range a.Events {
		if event.Instruction == "list_element" {
			n++
			if event.Line != 1 || event.Column != 6 {
				t.Fatal(event)
			}
		}
	}
	if n != 2 {
		t.Fatal(n)
	}
}
