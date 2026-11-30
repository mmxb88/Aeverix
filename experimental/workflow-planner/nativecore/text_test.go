package core

import (
	"context"
	"reflect"
	"testing"
)

func TestTextRunesParity(t *testing.T) {
	cases := []struct {
		src, out, err string
		strict        bool
	}{
		{`let s="é🙂a"; emit len(s); emit text_rune_count(s); emit text_rune_at(s,1);`, "7\n3\n128578\n", "", true},
		{`emit text_rune_count("e\u0301");`, "2\n", "", true},
		{`emit text_rune_at("\x00\ufffd",0); emit text_rune_at("\x00\ufffd",1);`, "0\n65533\n", "", true},
		{`emit text_rune_count("");`, "0\n", "", true},
		{`emit text_rune_at("a",-1);`, "", "text index out of bounds", true},
		{`emit text_rune_at("a",1);`, "", "text index out of bounds", true},
		{`emit text_rune_at("a\xff",0);`, "", "invalid UTF-8 text", true},
		{`emit text_rune_count("\xed\xa0\x80");`, "", "invalid UTF-8 text", true},
		{`emit text_rune_count("\xf0\x80\x80\x80");`, "", "invalid UTF-8 text", true},
		{`emit text_rune_count("\xe2\x82");`, "", "invalid UTF-8 text", true},
		{`emit text_rune_count(1);`, "", "argument type mismatch", false},
		{`emit text_rune_at("a",false);`, "", "argument type mismatch", false},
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
			for fuel := 1; fuel <= 32; fuel++ {
				a, e := Run(c.src, fuel)
				b, f := RunBytecode(c.src, fuel)
				if a != b || errText(e) != errText(f) {
					t.Fatal(fuel, a, e, b, f)
				}
			}
		})
	}
}
func TestTextRunesNativeBudget(t *testing.T) {
	s := "é🙂a"
	inputs := map[string]Value{"input_text": {Type: "string", String: &s}}
	p := Permissions{AllowEmit: true}
	ctx := context.Background()
	for _, c := range []struct {
		src, want string
		fuel      int
	}{{"emit text_rune_count(input_text);", "3", 7}, {"emit text_rune_at(input_text,0);", "233", 8}} {
		r, e := RunBoundContext(ctx, c.src, inputs, DefaultLimits(c.fuel), p)
		if e != nil || r.Steps != c.fuel || r.Values == nil || *(*r.Values)[0].Int != c.want {
			t.Fatal(r, e)
		}
		r, e = RunBoundContext(ctx, c.src, inputs, DefaultLimits(c.fuel-1), p)
		if e == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(r, e)
		}
	}
}
func TestTextRunesTrace(t *testing.T) {
	src := `emit text_rune_at("é🙂a",0);`
	p := Permissions{AllowEmit: true}
	ctx := context.Background()
	a, e := RunTraceContext(ctx, src, DefaultLimits(100), p, "reference")
	b, f := RunTraceContext(ctx, src, DefaultLimits(100), p, "bytecode")
	if e != nil || f != nil || !reflect.DeepEqual(a, b) {
		t.Fatal(a, e, b, f)
	}
	n := 0
	for _, event := range a.Events {
		if event.Instruction == "text_rune" {
			n++
			if event.Line != 1 || event.Column != 6 {
				t.Fatal(event)
			}
		}
	}
	if n != 3 {
		t.Fatal(n)
	}
}
