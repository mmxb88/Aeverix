package core

import (
	"context"
	"fmt"
	"strings"
	"testing"
)

var publicBoundaryNames = []string{
	"object_field_count", "object_node_count", "object_logical_bytes", "object_has",
	"object_list", "object_list_at", "object_list_count", "object_list_nodes",
	"object_list_filter", "object_list_sort", "object_list_group", "object_list_group_sum",
}

func TestNativePublicBoundaryCalls(t *testing.T) {
	// Deliberately use scalar arguments: no private literal syntax is needed
	// to test the public call gate. Arity and types must not bypass that gate.
	for _, name := range publicBoundaryNames {
		for _, src := range []string{
			fmt.Sprintf("emit %s(1);", name),
			fmt.Sprintf("if false { emit %s(1); } emit 42;", name),
			fmt.Sprintf("if true { emit 42; } else { emit %s(1); }", name),
			fmt.Sprintf("repeat 0 { emit %s(1); } emit 42;", name),
			fmt.Sprintf("fn unused():int = %s(1); emit 42;", name),
			fmt.Sprintf("emit choose(false,%s(1),42);", name),
			fmt.Sprintf("emit (%s)(1);", name),
		} {
			_, ce := Check(src)
			p, pe := Compile(src)
			if p != nil || ce == nil || pe == nil || ce.Error() != pe.Error() ||
				!strings.Contains(pe.Error(), "private operation "+name+" not available in public programs") {
				t.Fatal(name, src, p, ce, pe)
			}
			if r, e := RunBytecode(src, 100); r != (Result{}) || e == nil {
				t.Fatal("public bytecode accepted", src, r, e)
			}
		}
	}
}

func TestNativePublicBoundaryLocalFunctions(t *testing.T) {
	for _, name := range publicBoundaryNames {
		// Forward declaration from a function body. No global reservation.
		src := fmt.Sprintf("fn wrapper(x:int):int = %s(x); fn %s(x:int):int = x+1; emit wrapper(41);", name, name)
		if _, e := Check(src); e != nil {
			t.Fatal(name, e)
		}
		p, e := Compile(src)
		if e != nil || p == nil {
			t.Fatal(name, p, e)
		}
		want, e := Run(src, 100)
		if e != nil || want.Output != "42\n" {
			t.Fatal(name, want, e)
		}
		got, e := p.Execute(100)
		if e != nil || got != want {
			t.Fatal(name, got, e, want)
		}
		// Private engines keep the same local precedence.
		for _, engine := range []string{"reference", "bytecode"} {
			got, e := runNativeObjectBindings(context.Background(), src, nil, DefaultLimits(100), Permissions{AllowEmit:true}, 0, 0, engine)
			if e != nil || got != want {
				t.Fatal(name, engine, got, e, want)
			}
		}
	}
}

func TestNativePublicBoundaryLegacyDeferred(t *testing.T) {
	for _, src := range []string{
		"if false { emit unrelated_missing(1); } emit 42;",
		"emit choose(false, 1 / 0, 42);",
		"let object_list = 42; emit object_list;",
		"let object_has = 42; emit object_has;",
		"emit 42; // object_list_count(1)",
	} {
		p, e := Compile(src)
		if e != nil || p == nil {
			t.Fatal(src, p, e)
		}
		a, e := Run(src, 100)
		z, f := p.Execute(100)
		if e != nil || f != nil || a != z || a.Output != "42\n" {
			t.Fatal(src, a, e, z, f)
		}
	}
	src := "emit \"object_list_count(1)\";"
	if _, e := Check(src); e != nil {
		t.Fatal(e)
	}
	p, e := Compile(src)
	if e != nil || p == nil {
		t.Fatal(p,e)
	}
	r,e:=p.Execute(100)
	if e!=nil||r.Output!="object_list_count(1)\n" {
		t.Fatal(r,e)
	}
}

func TestNativePublicBoundaryBoundAndPrivate(t *testing.T) {
	src := "emit object_list_count(input_n);"
	types := map[string]string{"input_n":"int"}
	grant := Permissions{AllowEmit:true}
	if _, e := CheckBound(src, types, grant); e == nil {
		t.Fatal("bound checker accepted private operation")
	}
	if p, e := PrepareBound(src, types, grant); p != nil || e == nil {
		t.Fatal("bound compiler accepted private operation", p, e)
	}
	var plain Cache
	if p, e := plain.Get("emit object_list_count(1);"); p != nil || e == nil || plain.Stats() != (CacheStats{}) {
		t.Fatal("plain cache retained private call", p, e, plain.Stats())
	}
	var bound BoundCache
	if p, e := bound.Get(src, types, grant); p != nil || e == nil || bound.Stats() != (BoundCacheStats{}) {
		t.Fatal("bound cache retained private call", p, e, bound.Stats())
	}
	// Keep the existing literal guard, and verify private execution is not
	// accidentally disabled. Original failing tests remain unchanged.
	privateSrc := "let xs = object_list({v:1},{v:2}); emit object_list_count(xs);"
	if p,e:=Compile(privateSrc);p!=nil||e==nil {
		t.Fatal("public compiler accepted object literals",p,e)
	}
	for _, engine:=range []string{"reference","bytecode"} {
		got,e:=runNativeObjectBindings(context.Background(),privateSrc,nil,DefaultLimits(100),grant,9,36,engine)
		if e!=nil||got.Output!="2\n" {
			t.Fatal(engine,got,e)
		}
	}
}
