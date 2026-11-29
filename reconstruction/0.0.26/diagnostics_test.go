package core

import (
	"encoding/json"
	"reflect"
	"strings"
	"sync"
	"testing"
)

func TestDiagnosticVerifiedSemicolon(t *testing.T) {
	cases := []struct {
		src                  string
		offset, line, column int
	}{
		{"emit 42", 7, 1, 8},
		{"let x=1\nemit x;", 7, 1, 8},
		{"if true { emit 3 }", 16, 1, 17},
		{"emit \"é\" // comment\n", 9, 1, 9},
		{"fn f():int = 3\nemit f();", 14, 1, 15},
		{"emit 42\r\n", 7, 1, 8},
		{"\uFEFFemit 42", 10, 1, 8},
	}
	for _, c := range cases {
		r := Diagnose(c.src)
		if r.Status != "error" || len(r.Diagnostics) != 1 {
			t.Fatalf("%q: %+v", c.src, r)
		}
		d := r.Diagnostics[0]
		f := d.Fix
		if d.Code != "missing_semicolon" || d.Line != c.line || d.Column != c.column || f == nil || !f.Verified || f.Start != c.offset || f.End != c.offset || f.Replacement != ";" {
			t.Fatalf("%q: %+v fix %+v", c.src, d, f)
		}
		a, e := Check(c.src[:f.Start] + f.Replacement + c.src[f.End:])
		if e != nil || !reflect.DeepEqual(a, f.Analysis) {
			t.Fatalf("bad fix %v", e)
		}
	}
}
func TestDiagnosticStaticLocations(t *testing.T) {
	cases := []struct {
		src          string
		line, column int
	}{
		{"let x=1;\n  emit missing;", 2, 8},
		{"emit 1 + true;", 1, 6},
		{"if false {\n  emit unknown;\n}", 2, 8},
		{"fn f(a:int):int = a+missing;", 1, 21},
		{"emit \"é\"; emit missing;", 1, 16},
		{"assert 2;", 1, 1},
		{"let x=1; let x=2;", 1, 10},
	}
	for _, c := range cases {
		r := Diagnose(c.src)
		if len(r.Diagnostics) != 1 {
			t.Fatalf("%+v", r)
		}
		d := r.Diagnostics[0]
		if d.Code != "static_error" || d.Line != c.line || d.Column != c.column || d.Fix != nil {
			t.Fatalf("%q: %+v", c.src, d)
		}
	}
}
func TestDiagnosticRefusesUnverifiedAndNeverExecutes(t *testing.T) {
	rejected := []string{"emit missing", "emit 1\nemit 2", "emit (1+2", "emit 1+", "emit \"unterminated", "if true { emit 1", "emit 9223372036854775808", "emit 1 + true", "emit 1; @", "emit \xff", strings.Repeat(" ", MaxBytes+1)}
	for _, s := range rejected {
		r := Diagnose(s)
		if r.Status != "error" || len(r.Diagnostics) != 1 || r.Diagnostics[0].Fix != nil || r.Analysis != nil {
			t.Fatalf("unexpected report %q: %+v", s[:min(len(s), 50)], r)
		}
	}
	for _, s := range []string{"", "emit 1/0;", "assert false;", "fn f():int = f(); emit f();", "repeat 10000 {repeat 10000 {}}"} {
		r := Diagnose(s)
		if r.Status != "ok" || r.Analysis == nil || len(r.Diagnostics) != 0 {
			t.Fatalf("executed or rejected %q: %+v", s, r)
		}
	}
	r := Diagnose("emit 1/0")
	if r.Diagnostics[0].Fix == nil || !reflect.DeepEqual(r.Diagnostics[0].Fix.Analysis.RequiredPermissions, []string{"emit"}) {
		t.Fatal("static fix must not imply execution or permission")
	}
}
func TestDiagnosticDeterminismAndConcurrency(t *testing.T) {
	src := "let x=42\n emit x;"
	want, _ := json.Marshal(Diagnose(src))
	var wg sync.WaitGroup
	for i := 0; i < 64; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			b, _ := json.Marshal(Diagnose(src))
			if string(b) != string(want) {
				t.Error("nondeterministic diagnostic")
			}
		}()
	}
	wg.Wait()
}

func TestDiagnosticSyntaxCoordinates(t *testing.T) {
	for _, c := range []struct {
		src          string
		line, column int
	}{
		{"let x=1;\n  emit 1+;", 2, 10},
		{"emit 1 + / 2;", 1, 10},
	} {
		r := Diagnose(c.src)
		d := r.Diagnostics[0]
		if d.Code != "syntax_error" || d.Line != c.line || d.Column != c.column || d.Fix != nil {
			t.Fatalf("%q: %+v", c.src, d)
		}
	}
}
