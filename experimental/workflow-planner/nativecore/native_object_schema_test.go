package core

import (
	"fmt"
	"sync"
	"testing"
)

func schemaMust(t testing.TB, fields ...nativeObjectSchemaField) *nativeObjectSchema {
	t.Helper()
	s, err := newNativeObjectSchema(fields)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func TestNativeObjectSchemaCanonical(t *testing.T) {
	child := schemaMust(t, nativeObjectSchemaField{"amount", "int", nil})
	fields := []nativeObjectSchemaField{{"invoice", "object", child}, {"approved", "bool", nil}}
	s := schemaMust(t, fields...)
	q := schemaMust(t, fields[1], fields[0])
	fields[0].name = "changed"
	if s.canonical != "{approved:bool;invoice:{amount:int;};}" || s.canonical != q.canonical || s.depth != 2 || s.nodes != 4 {
		t.Fatal(s, q)
	}
	other := schemaMust(t, nativeObjectSchemaField{"invoice", "object", schemaMust(t, nativeObjectSchemaField{"amount", "string", nil})}, fields[1])
	if s.canonical == other.canonical {
		t.Fatal("type collision")
	}
}

func TestNativeObjectSchemaMatches(t *testing.T) {
	child := schemaMust(t, nativeObjectSchemaField{"x", "int", nil})
	s := schemaMust(t, nativeObjectSchemaField{"child", "object", child})
	good := objectMust(t, nativeObjectField{"child", objectMust(t, nativeObjectField{"x", int64(42)})})
	if !s.matches(good) || !schemaMust(t).matches(objectMust(t)) {
		t.Fatal("valid object rejected")
	}
	for _, o := range []*nativeObject{nil, {}, objectMust(t), objectMust(t, nativeObjectField{"child", true}), objectMust(t, nativeObjectField{"child", objectMust(t, nativeObjectField{"x", "42"})}), objectMust(t, nativeObjectField{"child", objectMust(t, nativeObjectField{"y", int64(42)})}), objectMust(t, nativeObjectField{"child", objectMust(t, nativeObjectField{"x", int64(42)}, nativeObjectField{"extra", true})})} {
		if s.matches(o) {
			t.Fatal("accepted wrong schema", o)
		}
	}
	if (&nativeObjectSchema{}).matches(good) || (*nativeObjectSchema)(nil).matches(good) {
		t.Fatal("accepted invalid schema")
	}
}

func TestNativeObjectSchemaLimits(t *testing.T) {
	for _, fs := range [][]nativeObjectSchemaField{{{"x", "object", nil}}, {{"x", "object", &nativeObjectSchema{}}}, {{"x", "int", schemaMust(t)}}, {{"x", "ints", nil}}, {{"x;", "bool", nil}}, {{"x", "int", nil}, {"x", "bool", nil}}, make([]nativeObjectSchemaField, maxObjectFields+1)} {
		if s, e := newNativeObjectSchema(fs); e == nil || s != nil {
			t.Fatal("accepted invalid schema", fs)
		}
	}
	s := schemaMust(t)
	for i := 1; i < maxObjectDepth; i++ {
		s = schemaMust(t, nativeObjectSchemaField{"x", "object", s})
	}
	if s.depth != maxObjectDepth {
		t.Fatal(s.depth)
	}
	if q, e := newNativeObjectSchema([]nativeObjectSchemaField{{"x", "object", s}}); e == nil || q != nil {
		t.Fatal("depth bypass")
	}
	fs := make([]nativeObjectSchemaField, 16)
	for i := range fs {
		fs[i] = nativeObjectSchemaField{fmt.Sprintf("x%d", i), "bool", nil}
	}
	child := schemaMust(t, fs...)
	for i := range fs {
		fs[i].typ, fs[i].child = "object", child
	}
	if s := schemaMust(t, fs[:15]...); s.nodes != maxObjectNodes {
		t.Fatal(s.nodes)
	}
	if q, e := newNativeObjectSchema(fs); e == nil || q != nil {
		t.Fatal("alias budget bypass")
	}
}

func TestNativeObjectSchemaConcurrent(t *testing.T) {
	s := schemaMust(t, nativeObjectSchemaField{"x", "string", nil})
	o := objectMust(t, nativeObjectField{"x", "hello"})
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 1000; j++ {
				if !s.matches(o) {
					t.Error("schema mismatch")
				}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkNativeObjectSchemaMatch(b *testing.B) {
	s := schemaMust(b, nativeObjectSchemaField{"child", "object", schemaMust(b, nativeObjectSchemaField{"x", "int", nil}, nativeObjectSchemaField{"y", "bool", nil})})
	child, err := newNativeObject([]nativeObjectField{{"x", int64(42)}, {"y", true}})
	if err != nil {
		b.Fatal(err)
	}
	o, err := newNativeObject([]nativeObjectField{{"child", child}})
	if err != nil {
		b.Fatal(err)
	}
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if !s.matches(o) {
			b.Fatal("schema mismatch")
		}
	}
}
