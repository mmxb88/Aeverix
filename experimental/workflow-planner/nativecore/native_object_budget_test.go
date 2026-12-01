package core

import (
	"strings"
	"testing"
)

func TestNativeObjectCumulativeBudget(t *testing.T) {
	b, err := newNativeObjectBudget(5, 20)
	if err != nil {
		t.Fatal(err)
	}
	child, err := b.build([]nativeObjectField{{"x", int64(42)}})
	if err != nil || b.nodesLeft != 3 || b.bytesLeft != 11 {
		t.Fatal(child, b, err)
	}
	root, err := b.build([]nativeObjectField{{"a", child}})
	if err != nil || b.nodesLeft != 0 || b.bytesLeft != 1 {
		t.Fatal(root, b, err)
	}
	if o, err := b.build(nil); err == nil || o != nil || b.nodesLeft != 0 || b.bytesLeft != 1 {
		t.Fatal(o, b, err)
	}
}

func TestNativeObjectBudgetRejectionAtomic(t *testing.T) {
	b, err := newNativeObjectBudget(3, 4)
	if err != nil {
		t.Fatal(err)
	}
	for _, fields := range [][]nativeObjectField{{{"x", "1234"}}, {{"x", true}, {"x", false}}, {{"x", strings.Repeat("a", maxObjectBytes)}}, {{"x", []byte{1}}}} {
		if o, err := b.build(fields); err == nil || o != nil || b.nodesLeft != 3 || b.bytesLeft != 4 {
			t.Fatal(o, b, err)
		}
	}
	if o, err := b.build([]nativeObjectField{{"x", "123"}}); err != nil || o == nil || b.nodesLeft != 1 || b.bytesLeft != 0 {
		t.Fatal(o, b, err)
	}
	if o, err := b.build(nil); err != nil || o == nil || b.nodesLeft != 0 || b.bytesLeft != 0 {
		t.Fatal(o, b, err)
	}
}

func TestNativeObjectBudgetImportsAndLimits(t *testing.T) {
	for _, pair := range [][2]int{{-1, 0}, {0, -1}, {maxObjectExecutionNodes + 1, 0}, {0, maxObjectExecutionBytes + 1}} {
		if b, err := newNativeObjectBudget(pair[0], pair[1]); err == nil || b != nil {
			t.Fatal(b, err)
		}
	}
	b, err := newNativeObjectBudget(4, 4)
	if err != nil {
		t.Fatal(err)
	}
	o := objectMust(t, nativeObjectField{"x", true})
	for i := 0; i < 2; i++ {
		if err := b.importObject(o); err != nil {
			t.Fatal(err)
		}
	}
	for _, v := range []*nativeObject{o, nil, {}} {
		if err := b.importObject(v); err == nil || b.nodesLeft != 0 || b.bytesLeft != 0 {
			t.Fatal(b, err)
		}
	}
	var nilBudget *nativeObjectBudget
	if o, err := nilBudget.build(nil); err == nil || o != nil {
		t.Fatal(o, err)
	}
	if err := nilBudget.importObject(o); err == nil {
		t.Fatal("nil budget accepted")
	}
}

func TestNativeObjectStaticPath(t *testing.T) {
	leaf := schemaMust(t, nativeObjectSchemaField{"amount", "int", nil}, nativeObjectSchemaField{"ok", "bool", nil})
	s := schemaMust(t, nativeObjectSchemaField{"invoice", "object", leaf}, nativeObjectSchemaField{"currency", "string", nil})
	for _, tc := range []struct {
		path  []string
		typ   string
		child *nativeObjectSchema
	}{{[]string{"invoice", "amount"}, "int", nil}, {[]string{"invoice", "ok"}, "bool", nil}, {[]string{"currency"}, "string", nil}, {[]string{"invoice"}, "object", leaf}} {
		f, ok := s.resolve(tc.path...)
		if !ok || f.typ != tc.typ || f.child != tc.child {
			t.Fatal(tc, f, ok)
		}
	}
	for _, path := range [][]string{nil, {"missing"}, {"invoice", "missing"}, {"currency", "x"}, {"invoice.amount"}, {"*"}, make([]string, maxObjectDepth+1)} {
		if f, ok := s.resolve(path...); ok || f != (nativeObjectSchemaField{}) {
			t.Fatal(path, f, ok)
		}
	}
	if _, ok := (*nativeObjectSchema)(nil).resolve("x"); ok {
		t.Fatal("nil schema accepted")
	}
}

func BenchmarkNativeObjectStaticPath(b *testing.B) {
	leaf := schemaMust(b, nativeObjectSchemaField{"amount", "int", nil})
	s := schemaMust(b, nativeObjectSchemaField{"invoice", "object", leaf})
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if f, ok := s.resolve("invoice", "amount"); !ok || f.typ != "int" {
			b.Fatal(f, ok)
		}
	}
}
