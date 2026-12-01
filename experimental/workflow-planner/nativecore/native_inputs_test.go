package core

import (
	"context"
	"errors"
	"reflect"
	"strconv"
	"strings"
	"testing"
)

func boundPtr[T any](v T) *T { return &v }
func TestNativeInputsExact(t *testing.T) {
	text := "é\n\"; emit 999; //\x00"
	inputs := map[string]Value{
		"input_text": {Type: "string", String: &text},
		"input_list": {Type: "ints", Ints: boundPtr([]string{"-9223372036854775808", "9007199254740993"})},
		"input_int":  {Type: "int", Int: boundPtr("9223372036854775807")},
		"input_bool": {Type: "bool", Bool: boundPtr(false)},
	}
	r, e := RunBoundContext(context.Background(), "emit input_text; emit input_list; emit input_int; emit input_bool; emit at(input_list, 1); emit len(input_text);", inputs, DefaultLimits(100), Permissions{AllowEmit: true})
	if e != nil || r.Values == nil || len(*r.Values) != 6 {
		t.Fatal(r, e)
	}
	v := *r.Values
	if !reflect.DeepEqual(v[:4], []Value{inputs["input_text"], inputs["input_list"], inputs["input_int"], inputs["input_bool"]}) || *v[4].Int != "9007199254740993" || *v[5].Int != strconv.Itoa(len(text)) {
		t.Fatal(v, len(text))
	}
}
func TestNativeInputsCheckAndScope(t *testing.T) {
	types := map[string]string{"input_x": "ints"}
	p := Permissions{AllowEmit: true}
	if _, e := CheckBound("fn f(xs:ints)->int { return at(xs,0); } emit f(input_x);", types, p); e != nil {
		t.Fatal(e)
	}
	for _, s := range []string{"emit input_x + 1;", "let input_x = 1;", "fn input_x()->int {return 1;} emit 2;", "fn f()->ints {return input_x;} emit f();"} {
		if _, e := CheckBound(s, types, p); e == nil {
			t.Fatal(s)
		}
	}
	if _, e := CheckBound("if false {emit input_x;}", types, Permissions{}); !errors.Is(e, ErrPermission) {
		t.Fatal(e)
	}
	if _, e := CheckBound("emit 1;", map[string]string{"input_x;emit 9;": "int"}, p); e == nil {
		t.Fatal("bad name")
	}
}
func TestNativeInputsInvalidUnion(t *testing.T) {
	for _, v := range []Value{{Type: "int", Int: boundPtr("01")}, {Type: "int", Int: boundPtr("9223372036854775808")}, {Type: "bool", Bool: boundPtr(true), Int: boundPtr("1")}, {Type: "string", StringBase64: boundPtr("/w==")}, {Type: "string", String: boundPtr("\xff")}, {Type: "ints", Ints: boundPtr([]string{"+1"})}, {Type: "ints", Ints: boundPtr(make([]string, MaxListLength+1))}, {Type: "int"}} {
		r, e := RunBoundContext(context.Background(), "emit input_x;", map[string]Value{"input_x": v}, DefaultLimits(100), Permissions{AllowEmit: true})
		if e == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(v, r, e)
		}
	}
}
func TestNativeInputsBudgets(t *testing.T) {
	inputs := map[string]Value{"input_x": {Type: "ints", Ints: boundPtr([]string{"1", "2"})}}
	p := Permissions{AllowEmit: true}
	for _, l := range []Limits{{1, 100, 2}, {100, 2, 2}, {100, 100, 1}} {
		r, e := RunBoundContext(context.Background(), "emit input_x;", inputs, l, p)
		if e == nil || r.Values != nil {
			t.Fatal(l, r, e)
		}
	}
	r, e := RunBoundContext(context.Background(), "let y = ints(3); emit count(input_x);", inputs, Limits{100, 100, 2}, p)
	if e == nil || r.Values != nil {
		t.Fatal(r, e)
	}
	r, e = RunBoundContext(context.Background(), "emit input_x;", inputs, Limits{3, 100, 2}, p)
	if e != nil || r.Steps != 3 {
		t.Fatal(r, e)
	}
	r, e = RunBoundContext(context.Background(), "emit input_x;", map[string]Value{"input_x": {Type: "string", String: boundPtr(strings.Repeat("a", MaxBoundInputBytes))}}, DefaultLimits(100), p)
	if e == nil || r.Values != nil {
		t.Fatal(r, e)
	}
}
func TestNativeInputsNoPartialOnCancelOrFailure(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	for _, c := range []context.Context{ctx, context.Background()} {
		r, e := RunBoundContext(c, "emit input_x; assert false;", map[string]Value{"input_x": {Type: "int", Int: boundPtr("7")}}, DefaultLimits(100), Permissions{AllowEmit: true})
		if e == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(r, e)
		}
	}
}
