package core

import (
	"fmt"
	"strings"
	"sync"
	"testing"
)

func objectMust(t *testing.T, fields ...nativeObjectField) *nativeObject {
	t.Helper()
	o, err := newNativeObject(fields)
	if err != nil {
		t.Fatal(err)
	}
	return o
}

func TestNativeObjectLookup(t *testing.T) {
	fields := []nativeObjectField{{"z", int64(9007199254740993)}, {"a", "é; emit 9;"}, {"b", false}}
	child := objectMust(t, fields...)
	fields[0] = nativeObjectField{"z", int64(0)}
	root := objectMust(t, nativeObjectField{"child", child})
	if root.depth != 2 || root.nodes != 5 || root.bytes != 5+3+8+len("é; emit 9;")+1 {
		t.Fatal(root.depth, root.nodes, root.bytes)
	}
	for _, tc := range []struct {
		name string
		want any
	}{{"z", int64(9007199254740993)}, {"a", "é; emit 9;"}, {"b", false}} {
		if got, ok := root.lookup("child", tc.name); !ok || got != tc.want {
			t.Fatal(tc.name, got, ok)
		}
	}
	for _, path := range [][]string{nil, {"missing"}, {"child", "z", "x"}, {"child", "a.b"}, {"child", ""}} {
		if v, ok := root.lookup(path...); ok || v != nil {
			t.Fatal(path, v)
		}
	}
	if got, ok := root.lookup("child"); !ok || got != child {
		t.Fatal(got, ok)
	}
}

func TestNativeObjectRejectsInvalid(t *testing.T) {
	for _, fields := range [][]nativeObjectField{
		{{"a", int64(1)}, {"a", true}}, {{"a.b", true}}, {{"1a", true}}, {{"é", true}}, {{strings.Repeat("a", 65), true}},
		{{"a", nil}}, {{"a", 1}}, {{"a", []int64{1}}}, {{"a", (*nativeObject)(nil)}}, {{"a", &nativeObject{}}}, {{"a", "\xff"}},
		make([]nativeObjectField, maxObjectFields+1),
	} {
		if o, err := newNativeObject(fields); err == nil || o != nil {
			t.Fatal(fields, o, err)
		}
	}
}

func TestNativeObjectBudgets(t *testing.T) {
	empty := objectMust(t)
	o := empty
	for i := 1; i < maxObjectDepth; i++ {
		o = objectMust(t, nativeObjectField{"x", o})
	}
	if o.depth != maxObjectDepth {
		t.Fatal(o.depth)
	}
	if v, e := newNativeObject([]nativeObjectField{{"x", o}}); e == nil || v != nil {
		t.Fatal(v, e)
	}
	full := objectMust(t, nativeObjectField{"x", strings.Repeat("a", maxObjectBytes-1)})
	if full.bytes != maxObjectBytes {
		t.Fatal(full.bytes)
	}
	if v, e := newNativeObject([]nativeObjectField{{"x", full}}); e == nil || v != nil {
		t.Fatal(v, e)
	}
	fields := make([]nativeObjectField, maxObjectFields)
	for i := range fields {
		fields[i] = nativeObjectField{fmt.Sprintf("x%d", i), true}
	}
	child := objectMust(t, fields...)
	for i := range fields {
		fields[i].value = child
	}
	if v, e := newNativeObject(fields); e == nil || v != nil {
		t.Fatal("shared child bypassed node budget", v, e)
	}
	if o := objectMust(t, fields[:15]...); o.nodes != 256 {
		t.Fatal(o.nodes)
	}
}

func TestNativeObjectConcurrentLookup(t *testing.T) {
	o := objectMust(t, nativeObjectField{"x", objectMust(t, nativeObjectField{"y", int64(42)})})
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 1000; j++ {
				if v, ok := o.lookup("x", "y"); !ok || v != int64(42) {
					t.Error(v, ok)
				}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkNativeObjectLookup(b *testing.B) {
	child, err := newNativeObject([]nativeObjectField{{"amount", int64(42)}})
	if err != nil {
		b.Fatal(err)
	}
	o, err := newNativeObject([]nativeObjectField{{"invoice", child}})
	if err != nil {
		b.Fatal(err)
	}
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if v, ok := o.lookup("invoice", "amount"); !ok || v != int64(42) {
			b.Fatal(v, ok)
		}
	}
}
