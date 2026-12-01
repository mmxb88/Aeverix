package core

import (
	"fmt"
	"go/ast"
	"reflect"
	"strings"
	"testing"
)

func TestNativeObjectProgramSyntax(t *testing.T) {
	src := "let order = {invoice: {amount: 40 + 2}, approved: true};\nemit order.invoice.amount;"
	positions := make(map[ast.Expr]sourcePosition)
	p, err := parseNativeObjectProgram(src, positions)
	if err != nil || len(p) != 2 {
		t.Fatal(p, err)
	}
	outer, ok := p[0].expr.(*ast.CompositeLit)
	if !ok || len(outer.Elts) != 2 {
		t.Fatal("outer object AST")
	}
	invoice := outer.Elts[0].(*ast.KeyValueExpr)
	inner := invoice.Value.(*ast.CompositeLit)
	amount := inner.Elts[0].(*ast.KeyValueExpr)
	if invoice.Key.(*ast.Ident).Name != "invoice" || amount.Key.(*ast.Ident).Name != "amount" {
		t.Fatal("field names")
	}
	if _, ok := amount.Value.(*ast.BinaryExpr); !ok {
		t.Fatal("field expression lost")
	}
	path := p[1].expr.(*ast.SelectorExpr)
	if path.Sel.Name != "amount" || path.X.(*ast.SelectorExpr).Sel.Name != "invoice" {
		t.Fatal("selector path")
	}
	if positions[outer] != (sourcePosition{1, 13}) || positions[inner] != (sourcePosition{1, 23}) || positions[path] != (sourcePosition{2, 6}) {
		t.Fatal("incorrect source positions", positions[outer], positions[inner], positions[path])
	}
	for _, src := range []string{
		"let x = {};",
		"let x = {a: 1,};",
		"if ({ok: true}).ok { emit 1; }",
		"let x = choose(true, {a: 1}, {a: 2});",
		"fn f(): int = ({a: {b: 42}}).a.b;",
		"let x = {text: \"{a: 1};\", flag: true};",
	} {
		if p, err := parseNativeObjectProgram(src, nil); err != nil || len(p) == 0 {
			t.Errorf("valid syntax rejected: %q: %v", src, err)
		}
	}
}

func TestNativeObjectProgramSyntaxRejects(t *testing.T) {
	for _, src := range []string{
		"let x = {a: 1, a: 2};",
		"let x = {a: {b: 1, b: 2}};",
		"let x = {1};",
		"let x = {\"a\": 1};",
		"let x = {_a: 1};",
		"let x = {é: 1};",
		"let x = {a: 1;};",
		"let x = {a: };",
		"let x = {a: {b: 1};",
		"let x = {a: 1}};",
		"emit x._a;",
		"let x = struct{}{a: 1};",
		"let x = []int{1};",
		"if {ok: true}.ok { emit 1; }",
	} {
		if p, err := parseNativeObjectProgram(src, nil); err == nil || p != nil {
			t.Errorf("invalid syntax accepted: %q: %v", src, err)
		}
	}
}

func TestNativeObjectProgramSyntaxLimits(t *testing.T) {
	for _, n := range []int{maxObjectDepth, maxObjectDepth + 1} {
		src := "let x = " + strings.Repeat("{a:", n) + "1" + strings.Repeat("}", n) + ";"
		_, err := parseNativeObjectProgram(src, nil)
		if (err == nil) != (n == maxObjectDepth) {
			t.Fatal(n, err)
		}
	}
	for _, n := range []int{maxObjectFields, maxObjectFields + 1} {
		fields := make([]string, n)
		for i := range fields {
			fields[i] = fmt.Sprintf("a%d: 1", i)
		}
		_, err := parseNativeObjectProgram("let x = {"+strings.Join(fields, ",")+"};", nil)
		if (err == nil) != (n == maxObjectFields) {
			t.Fatal(n, err)
		}
	}
	for _, n := range []int{64, 65} {
		_, err := parseNativeObjectProgram("let x = {"+strings.Repeat("a", n)+": 1};", nil)
		if (err == nil) != (n == 64) {
			t.Fatal(n, err)
		}
	}
	if p, err := parseNativeObjectProgram(strings.Repeat(" ", MaxBytes+1), nil); err == nil || p != nil {
		t.Fatal("source limit", err)
	}
}

func TestNativeObjectProgramSyntaxCompatibility(t *testing.T) {
	for _, src := range []string{
		"let object = true; if object { emit 1; }",
		"let x = 2; repeat x { emit x + 1; }",
		"fn f(x: int): int = x * 2; emit f(21);",
		"let s = \"{not an object}\"; emit s;",
	} {
		want, oldErr := parse(src)
		got, newErr := parseNativeObjectProgram(src, nil)
		if oldErr != nil || newErr != nil || !reflect.DeepEqual(want, got) {
			t.Fatal(src, oldErr, newErr)
		}
	}
	src := "if false { let x = {a: 1}; } emit 42;"
	if _, err := parseNativeObjectProgram(src, nil); err != nil {
		t.Fatal(err)
	}
	if _, err := parse(src); err == nil {
		t.Fatal("ordinary parser enabled object expressions")
	}
	if _, err := Check(src); err == nil {
		t.Fatal("ordinary checker enabled object expressions")
	}
	if _, err := Compile(src); err == nil {
		t.Fatal("ordinary compiler enabled object expressions")
	}
	if result, err := Run(src, 100); err == nil || result != (Result{}) {
		t.Fatal("ordinary interpreter enabled object expressions", result, err)
	}
}

func FuzzNativeObjectProgramSyntax(f *testing.F) {
	for _, src := range []string{"let x = {};", "emit ({a: {b: 1}}).a.b;", "let x = {a:1,a:2};", "if true { emit 1; }", "let x = {a: {{{"} {
		f.Add(src)
	}
	f.Fuzz(func(t *testing.T, src string) {
		p, err := parseNativeObjectProgram(src, nil)
		if err != nil && p != nil {
			t.Fatal("partial syntax tree returned after rejection")
		}
	})
}
