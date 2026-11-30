package core

import (
	"fmt"
	"reflect"
	"strings"
	"testing"
)

func TestNativeObjectStaticTypes(t *testing.T) {
	src := `
let order = {invoice: {amount: 40 + 2, currency: "CAD"}, approved: true};
let invoice = order.invoice;
let amount = invoice.amount;
let currency = order.invoice.currency;
let approved = order.approved;
let total = amount * 2;
let empty = {};
let alias = choose(approved, {b: true, a: invoice}, {a: {currency: "USD", amount: 7}, b: false});
assert alias.b;
emit alias.a.amount;
`
	got, err := checkNativeObjectProgram(src)
	if err != nil {
		t.Fatal(err)
	}
	expected, err := parseNativeObjectSchema("{invoice:{amount:int;currency:string;};approved:bool;}")
	if err != nil {
		t.Fatal(err)
	}
	want := map[string]string{
		"order": expected.canonical, "invoice": "{amount:int;currency:string;}",
		"amount": "int", "currency": "string", "approved": "bool", "total": "int",
		"empty": "{}", "alias": "{a:{amount:int;currency:string;};b:bool;}",
	}
	if !reflect.DeepEqual(got, want) {
		t.Fatal(got, want)
	}
}

func TestNativeObjectStaticRejects(t *testing.T) {
	cases := []struct{ src, reason string }{
		{"let x = {a: {b: 1}}; emit x.a.missing;", "unknown object field"},
		{"let x = {a: 1}; emit x.a.b;", "object selector requires"},
		{"emit missing.a;", "undefined"},
		{"let x = {a: true}; emit x.a + 1;", "operand type mismatch"},
		{"let x = {a: ints(1, 2)};", "unsupported schema type"},
		{"let x = choose(true, {a: 1}, {a: false});", "choose branch type mismatch"},
		{"let x = choose(true, {a: {b: 1}}, {a: {b: 1, c: 2}});", "choose branch type mismatch"},
		{"let x = choose(true, {a: 1}, {b: 1});", "choose branch type mismatch"},
		{"let x = {a: 1}; assert x == x;", "unsupported expression"},
		{"let x = {a: 1}; assert x != x;", "unsupported expression"},
		{"emit {a: 1};", "object output not supported"},
		{"assert {a: true};", "assert needs boolean"},
		{"if true { let x = {a: 1}; } emit x.a;", "undefined"},
		{"if false { let x = {}; emit x.missing; }", "unknown object field"},
		{"fn f(): int = ({a: true}).a;", "return type mismatch"},
		{"fn f(x: int): int = x; emit f({a: 1});", "argument type mismatch"},
		{"let x = {a: 1}; let y = x.a();", "only named local functions"},
		{"let x = {a: 1, a: 2};", "duplicate object field"},
	}
	for i, tc := range cases {
		t.Run(fmt.Sprint(i), func(t *testing.T) {
			got, err := checkNativeObjectProgram(tc.src)
			if err == nil || got != nil || !strings.Contains(err.Error(), tc.reason) {
				t.Fatalf("expected %q for %q; got %v, %v", tc.reason, tc.src, got, err)
			}
		})
	}
}

func TestNativeObjectStaticLimits(t *testing.T) {
	// Depth is enforced on the inferred schema, even across separately
	// parsed aliases whose literal brace depth is only one.
	var src strings.Builder
	src.WriteString("let x1 = {};")
	for i := 2; i <= maxObjectDepth; i++ {
		fmt.Fprintf(&src, "let x%d = {a: x%d};", i, i-1)
	}
	if got, err := checkNativeObjectProgram(src.String()); err != nil || got["x8"] == "" {
		t.Fatal(got, err)
	}
	if got, err := checkNativeObjectProgram(src.String()+"let overflow = {a: x8};"); err == nil || got != nil {
		t.Fatal("semantic depth bypass", got, err)
	}
	// 1 root + 15 occurrences of a 17-node child = exactly 256 nodes.
	fields := make([]string, 16)
	for i := range fields {
		fields[i] = fmt.Sprintf("a%d: true", i)
	}
	base := "let leaf = {" + strings.Join(fields, ",") + "};"
	for i := range fields {
		fields[i] = fmt.Sprintf("a%d: leaf", i)
	}
	if _, err := checkNativeObjectProgram(base + "let root = {" + strings.Join(fields[:15], ",") + "};"); err != nil {
		t.Fatal(err)
	}
	if got, err := checkNativeObjectProgram(base + "let root = {" + strings.Join(fields, ",") + "};"); err == nil || got != nil {
		t.Fatal("semantic node limit bypass", got, err)
	}
}

func TestNativeObjectStaticCompatibility(t *testing.T) {
	for _, src := range []string{
		"let object = true; if object { emit 1; }",
		"fn f(x: int): int = x * 2; let result = f(21); emit result;",
		"let xs = ints(1, 2); let b = true; assert b;",
		"let x = 2; repeat x { let y = x + 1; emit y; }",
		"fn f(): int = ({a: {b: 42}}).a.b; emit f();",
		"if ({ok: true}).ok { let x = {a: 1}; emit x.a; }",
	} {
		if _, err := checkNativeObjectProgram(src); err != nil {
			t.Fatal(src, err)
		}
	}
	for _, src := range []string{
		"let object = true; if object { emit 1; }",
		"fn f(x: int): int = x * 2; let result = f(21); emit result;",
		"let xs = ints(1, 2); let b = true; assert b;",
	} {
		if _, err := Check(src); err != nil {
			t.Fatal(src, err)
		}
	}
	src := "let x = {a: {b: 42}}; emit x.a.b;"
	if _, err := checkNativeObjectProgram(src); err != nil {
		t.Fatal(err)
	}
	if _, err := Check(src); err == nil {
		t.Fatal("public checker enabled")
	}
	if _, err := Compile(src); err == nil {
		t.Fatal("public compiler enabled")
	}
	if result, err := Run(src, 100); err == nil || result != (Result{}) {
		t.Fatal("public interpreter enabled", result, err)
	}
}

func FuzzNativeObjectStatic(f *testing.F) {
	for _, src := range []string{
		"let x = {a: {b: 42}}; emit x.a.b;",
		"let x = choose(true, {a: 1}, {a: false});",
		"let x = {}; emit x.a;",
		"let x = 1; emit x;",
		"let x = {a: ints(1)};",
	} {
		f.Add(src)
	}
	f.Fuzz(func(t *testing.T, src string) {
		got, err := checkNativeObjectProgram(src)
		if err != nil {
			if got != nil {
				t.Fatal("partial types returned")
			}
			return
		}
		for _, typ := range got {
			switch typ {
			case "int", "bool", "string", "ints":
			default:
				s, err := parseNativeObjectSchema(typ)
				if err != nil || s.canonical != typ {
					t.Fatal("noncanonical object type", typ, err)
				}
			}
		}
	})
}
