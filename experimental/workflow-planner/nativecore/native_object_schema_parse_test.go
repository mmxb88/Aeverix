package core

import (
	"fmt"
	"strings"
	"testing"
)

func TestNativeObjectSchemaParseRoundTrip(t *testing.T) {
	for _, tc := range []struct{ src, canonical string }{
		{"{}", "{}"},
		{" { z : string ; a : { y : bool ; x : int ; } ; } \r\n", "{a:{x:int;y:bool;};z:string;}"},
		{"{Z9_:int;A:bool;}", "{A:bool;Z9_:int;}"},
		{"{empty:{};}", "{empty:{};}"},
	} {
		s, err := parseNativeObjectSchema(tc.src)
		if err != nil || s == nil || s.canonical != tc.canonical {
			t.Fatal(tc, s, err)
		}
		q, err := parseNativeObjectSchema(s.canonical)
		if err != nil || q.canonical != s.canonical || q.depth != s.depth || q.nodes != s.nodes {
			t.Fatal(s, q, err)
		}
	}
	s, err := parseNativeObjectSchema("{nested:{amount:int;};ok:bool;}")
	child, e := newNativeObject([]nativeObjectField{{"amount", int64(9007199254740993)}})
	if e != nil {
		t.Fatal(e)
	}
	o, e := newNativeObject([]nativeObjectField{{"ok", false}, {"nested", child}})
	if err != nil || e != nil || !s.matches(o) {
		t.Fatal(s, o, err, e)
	}
}

func TestNativeObjectSchemaParseRejects(t *testing.T) {
	for _, src := range []string{"", "int", "{", "}", "{x:int}", "{x int;}", "{x:object;}", "{x:ints;}", "{x:int;;}", "{x:int;x:bool;}", "{x:{y:int;y:bool;};}", "{x:int;}{}", "{x:int;} emit 1;", "{x:in t;}", "{x:int/*c*/;}", "{1x:int;}", "{_x:int;}", "{é:int;}", "{x:\xff;}", "{x:int;\x00}", "{x:int;\u00a0}", "{x:{y:int;};", "{" + strings.Repeat("a", 65) + ":int;}"} {
		if s, err := parseNativeObjectSchema(src); err == nil || s != nil {
			t.Fatalf("accepted %q: %v %v", src, s, err)
		}
	}
}

func TestNativeObjectSchemaParseLimits(t *testing.T) {
	check := func(src string, ok bool) *nativeObjectSchema {
		t.Helper()
		s, err := parseNativeObjectSchema(src)
		if ok != (err == nil && s != nil) || (!ok && s != nil) {
			t.Fatal("unexpected parse status", len(src), ok, s, err)
		}
		return s
	}
	depth := strings.Repeat("{x:", maxObjectDepth-1) + "{}" + strings.Repeat(";}", maxObjectDepth-1)
	if s := check(depth, true); s.depth != maxObjectDepth {
		t.Fatal(s.depth)
	}
	check("{x:"+depth+";}", false)
	var fields strings.Builder
	for i := 0; i < maxObjectFields; i++ {
		fmt.Fprintf(&fields, "x%d:int;", i)
	}
	child := "{" + fields.String() + "}"
	check(child, true)
	check("{"+fields.String()+"extra:int;}", false)
	var root strings.Builder
	for i := 0; i < 15; i++ {
		fmt.Fprintf(&root, "x%d:%s;", i, child)
	}
	if s := check("{"+root.String()+"}", true); s.nodes != maxObjectNodes {
		t.Fatal(s.nodes)
	}
	check("{"+root.String()+"extra:int;}", false)
	check(strings.Repeat(" ", maxObjectBytes-2)+"{}", true)
	check(strings.Repeat(" ", maxObjectBytes-1)+"{}", false)
	check("{"+strings.Repeat("x", 64)+":int;}", true)
}

func FuzzNativeObjectSchemaParse(f *testing.F) {
	for _, src := range []string{"{}", "{x:{y:int;};z:bool;}", "{x:int;x:string;}", "{x:\xff;}", "{x:{"} {
		f.Add(src)
	}
	f.Fuzz(func(t *testing.T, src string) {
		s, err := parseNativeObjectSchema(src)
		if err != nil {
			if s != nil {
				t.Fatal("partial schema")
			}
			return
		}
		if s == nil || s.depth < 1 || s.depth > maxObjectDepth || s.nodes < 1 || s.nodes > maxObjectNodes {
			t.Fatal("invalid schema")
		}
		q, err := parseNativeObjectSchema(s.canonical)
		if err != nil || q.canonical != s.canonical || q.nodes != s.nodes || q.depth != s.depth {
			t.Fatal("round trip failed", err)
		}
	})
}
