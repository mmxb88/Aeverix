package core

import (
	"context"
	"reflect"
	"testing"
)

func TestListSearchParity(t *testing.T) {
	cases := []struct {
		src, out, err string
		strict        bool
	}{
		{`let xs=ints(6,7,6,-3); emit list_index(xs,6); emit list_frequency(xs,6);`, "0\n2\n", "", true},
		{`emit list_index(ints(6,7,6,-3),-3);`, "3\n", "", true},
		{`emit list_index(ints(6,7),8); emit list_frequency(ints(6,7),8);`, "-1\n0\n", "", true},
		{`emit list_index(ints(),1); emit list_frequency(ints(),1);`, "-1\n0\n", "", true},
		{`emit list_index(ints(9007199254740993,9007199254740992),9007199254740992);`, "1\n", "", true},
		{`fn f(xs:ints)->int {return list_frequency(xs,7);} emit f(ints(7,7,6));`, "2\n", "", true},
		{`emit list_index(1,2);`, "", "argument type mismatch", false},
		{`emit list_frequency(ints(1),true);`, "", "argument type mismatch", false},
		{`emit list_index(ints(1));`, "", "argument count mismatch", false},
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

func TestListSearchBoundFuel(t *testing.T) {
	xs := []string{"6", "7", "6"}
	inputs := map[string]Value{"input_x": {Type: "ints", Ints: &xs}}
	p := Permissions{AllowEmit: true}
	ctx := context.Background()
	for _, c := range []struct {
		src, want string
		fuel      int
	}{
		{"emit list_index(input_x,6);", "0", 6},
		{"emit list_index(input_x,7);", "1", 7},
		{"emit list_index(input_x,8);", "-1", 8},
		{"emit list_frequency(input_x,6);", "2", 8},
	} {
		r, e := RunBoundContext(ctx, c.src, inputs, DefaultLimits(c.fuel), p)
		if e != nil || r.Steps != c.fuel || r.Values == nil || *(*r.Values)[0].Int != c.want {
			t.Fatal(c, r, e)
		}
		r, e = RunBoundContext(ctx, c.src, inputs, DefaultLimits(c.fuel-1), p)
		if e == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(c, r, e)
		}
	}
}

func TestListSearchTrace(t *testing.T) {
	for _, c := range []struct {
		src  string
		want int
	}{{"emit list_index(ints(2,3,2),2);", 1}, {"emit list_frequency(ints(2,3,2),2);", 3}} {
		p := Permissions{AllowEmit: true}
		ctx := context.Background()
		a, e := RunTraceContext(ctx, c.src, DefaultLimits(100), p, "reference")
		b, f := RunTraceContext(ctx, c.src, DefaultLimits(100), p, "bytecode")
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
		if n != c.want {
			t.Fatal(n, c.want)
		}
	}
}
