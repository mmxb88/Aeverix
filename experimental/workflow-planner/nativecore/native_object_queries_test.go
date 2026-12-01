package core

import (
	"context"
	"strings"
	"testing"
)

func TestNativeObjectQueriesParity(t *testing.T) {
	src := `let x = {a: {b: 42}, ok: true}; emit object_field_count(x); emit object_node_count(x); emit object_logical_bytes(x); emit object_has(x, "a"); emit object_has(x, "missing"); emit object_has(x.a, "b");`
	// Child 2 nodes/9 bytes, root 4 nodes/13 bytes; construction totals 6/22.
	// 5 initial ticks, 3 each for first three emits, 4+4+5 for has.
	const want = "2\n4\n13\ntrue\nfalse\ntrue\n"
	grant := Permissions{AllowEmit:true}
	for _, engine := range []string{"reference", "bytecode"} {
		got, err := runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(27),grant,6,22,engine)
		if err != nil || got != (Result{Output:want,Steps:27}) {
			t.Fatal(engine,got,err)
		}
	}
	for fuel:=1;fuel<=30;fuel++ {
		equalNativeObjectBytecode(t,src,DefaultLimits(fuel),grant,6,22)
	}
	empty := `let x = {}; emit object_field_count(x); emit object_node_count(x); emit object_logical_bytes(x); emit object_has(x,"x");`
	got, err := runNativeObjectBytecode(context.Background(),empty,DefaultLimits(100),grant,1,0)
	if err!=nil || got.Output!="0\n1\n0\nfalse\n" {t.Fatal(got,err)}
}

func TestNativeObjectQueriesBindings(t *testing.T) {
	in := nativeBindingFixture(t)
	src := `emit object_field_count(input_order); emit object_node_count(input_order); emit object_logical_bytes(input_order); emit object_has(input_order.invoice,"amount");`
	for _,engine := range []string{"reference","bytecode"} {
		got,err:=runNativeObjectBindings(context.Background(),src,in,DefaultLimits(15),Permissions{AllowEmit:true},4,24,engine)
		if err!=nil || got!=(Result{Output:"2\n4\n24\ntrue\n",Steps:15}) {t.Fatal(engine,got,err)}
	}
}

func TestNativeObjectQueriesRejects(t *testing.T) {
	grant:=Permissions{AllowEmit:true}
	for _,tc:=range []struct{src,reason string}{
		{`emit object_field_count(1);`,"object query requires object"},
		{`emit object_has({}, 1);`,"object query requires string"},
		{`emit object_has({});`,"argument count mismatch"},
		{`emit 7; emit object_has({}, "a.b");`,"invalid object query field name"},
		{`emit 7; emit object_has({}, "");`,"invalid object query field name"},
		{`emit 7; emit object_has({}, "\xff");`,"invalid object query field name"},
	} {
		equalNativeObjectBytecode(t,tc.src,DefaultLimits(100),grant,10,100)
		r,e:=runNativeObjectProgram(context.Background(),tc.src,DefaultLimits(100),grant,10,100)
		if r!=(Result{})||e==nil||!strings.Contains(e.Error(),tc.reason){t.Fatal(tc.src,r,e)}
	}
	src:=`let x={a:1}; emit object_node_count(x);`
	equalNativeObjectBytecode(t,src,DefaultLimits(100),grant,1,9)
	if _,e:=Check("emit object_field_count(1);");e==nil {t.Fatal("public checker enabled")}
	if r,e:=Run("emit object_field_count(1);",100);r!=(Result{})||e==nil {t.Fatal("public reference enabled",r,e)}
	if r,e:=RunBytecode("emit object_field_count(1);",100);r!=(Result{})||e==nil {t.Fatal("public VM enabled",r,e)}
}

func TestNativeObjectQueriesLocalFunctionPrecedence(t *testing.T) {
	// Includes forward reference in a function compiled before the local
	// function with a query-like name. Legacy names are not reserved.
	src:=`fn wrapper(x:int):int = object_field_count(x); fn object_field_count(x:int):int = x+1; emit wrapper(41);`
	want,e:=Run(src,100)
	if e!=nil || want.Output!="42\n" {t.Fatal(want,e)}
	for _,engine:=range []string{"reference","bytecode"} {
		got,err:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(100),Permissions{AllowEmit:true},0,0,engine)
		if err!=nil || got!=want {t.Fatal(engine,got,err,want)}
	}
	if _,err:=Check(src);err!=nil {t.Fatal(err)}
}
