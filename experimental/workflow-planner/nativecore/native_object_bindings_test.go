package core

import (
	"context"
	"encoding/json"
	"errors"
	"strings"
	"sync"
	"testing"
)

func nativeBindingFixture(t testing.TB) map[string]nativeObjectBinding {
	t.Helper()
	s, err := parseNativeObjectSchema("{invoice:{amount:int;};ok:bool;}")
	if err != nil {
		t.Fatal(err)
	}
	wire := `{"type":"object","fields":{"invoice":{"type":"object","fields":{"amount":{"type":"int","int":"42"}}},"ok":{"type":"bool","bool":true}}}`
	if !json.Valid([]byte(wire)) {
		t.Fatal("invalid positive JSON fixture")
	}
	return map[string]nativeObjectBinding{"input_order": {schema:s, wire: wire}}
}

func TestNativeObjectBindingsParity(t *testing.T) {
	in := nativeBindingFixture(t)
	src := "emit input_order.invoice.amount;"
	// Import: 4 nodes, 24 bytes (7+6+8+2+1); fuel: binding+emit+two selectors+identifier.
	for _, engine := range []string{"reference", "bytecode"} {
		got, err := runNativeObjectBindings(context.Background(), src, in, DefaultLimits(5), Permissions{AllowEmit:true}, 4, 24, engine)
		if err != nil || got != (Result{Output:"42\n", Steps:5}) {
			t.Fatal(engine, got, err)
		}
		// Imported children are also registered for new object schemas.
		src2 := "let x = {a: input_order.invoice}; emit x.a.amount;"
		got, err = runNativeObjectBindings(context.Background(), src2, in, DefaultLimits(9), Permissions{AllowEmit:true}, 7, 39, engine)
		if err != nil || got != (Result{Output:"42\n", Steps:9}) {
			t.Fatal(engine, got, err)
		}
	}
	for fuel:=1; fuel<=12; fuel++ {
		a,e:=runNativeObjectBindings(context.Background(),src,in,DefaultLimits(fuel),Permissions{AllowEmit:true},4,24,"reference")
		b,f:=runNativeObjectBindings(context.Background(),src,in,DefaultLimits(fuel),Permissions{AllowEmit:true},4,24,"bytecode")
		if a!=b || (e==nil)!=(f==nil) || (e!=nil && e.Error()!=f.Error()) {
			t.Fatal(fuel,a,e,b,f)
		}
	}
}

func TestNativeObjectBindingsRejections(t *testing.T) {
	in:=nativeBindingFixture(t)
	for _, engine:=range []string{"reference","bytecode"} {
		for _, tc:=range []struct{src string; fuel,nodes,bytes int; reason string}{
			{"emit input_order.invoice.amount;",4,4,24,"instruction budget"},
			{"emit input_order.invoice.amount;",10,3,24,"cumulative object budget"},
			{"emit input_order.invoice.amount;",10,4,23,"logical byte limit"},
			{"emit input_order.invoice.missing;",10,4,24,"unknown object field"},
			{"let input_order = {}; emit 1;",10,4,24,"duplicate name"},
			{"fn input_order(): int = 1; emit 1;",10,4,24,"input conflicts with function"},
			{"fn f(): int = input_order.invoice.amount; emit f();",10,4,24,"undefined"},
			{"emit input_order;",10,4,24,"object output not supported"},
			{"emit 7; let x = {a: input_order.invoice}; emit x.a.amount;",100,6,39,"cumulative object budget"},
		} {
			got,err:=runNativeObjectBindings(context.Background(),tc.src,in,DefaultLimits(tc.fuel),Permissions{AllowEmit:true},tc.nodes,tc.bytes,engine)
			if got!=(Result{}) || err==nil || !strings.Contains(err.Error(),tc.reason) {
				t.Fatal(engine,tc,got,err)
			}
		}
		got,err:=runNativeObjectBindings(context.Background(),"if false {emit 1;} ",in,DefaultLimits(10),Permissions{},4,24,engine)
		if got!=(Result{}) || !errors.Is(err,ErrPermission) {t.Fatal(engine,got,err)}
	}
}

func TestNativeObjectBindingsDataAndIsolation(t *testing.T) {
	s:=schemaMust(t,nativeObjectSchemaField{"text","string",nil})
	text:="emit 999; { malicious: true }"
	o:=objectMust(t,nativeObjectField{"text",text})
	wire,err:=encodeNativeObjectJSON(context.Background(),o,s,MaxHostOutputBytes)
	if err!=nil {t.Fatal(err)}
	in:=map[string]nativeObjectBinding{"input_data":{s,wire}}
	for _,engine:=range []string{"reference","bytecode"} {
		got,err:=runNativeObjectBindings(context.Background(),"emit input_data.text;",in,DefaultLimits(10),Permissions{AllowEmit:true},2,o.bytes,engine)
		if err!=nil || got.Output!=text+"\n" || got.Steps!=4 {t.Fatal(engine,got,err)}
		bad:=map[string]nativeObjectBinding{"bad":{s,wire}}
		if r,e:=runNativeObjectBindings(context.Background(),"emit 1;",bad,DefaultLimits(10),Permissions{AllowEmit:true},2,o.bytes,engine);r!=(Result{})||e==nil {t.Fatal(r,e)}
		large:=map[string]nativeObjectBinding{"input_data":{s,strings.Repeat(" ",MaxHostOutputBytes)}}
		if r,e:=runNativeObjectBindings(context.Background(),"emit 1;",large,DefaultLimits(10),Permissions{AllowEmit:true},2,o.bytes,engine);r!=(Result{})||e==nil {t.Fatal(r,e)}
	}
	if _,err:=CheckBound("emit input_data.text;",map[string]string{"input_data":s.canonical},Permissions{AllowEmit:true});err==nil {t.Fatal("public bound checker enabled")}
}

func TestNativeObjectBindingsCancellationAndConcurrency(t *testing.T) {
	in:=nativeBindingFixture(t)
	src:="emit input_order.invoice.amount; repeat 100 { assert input_order.ok; }"
	for _,engine:=range []string{"reference","bytecode"} {
		for _,n:=range []int64{1,4,10,20,40,100} {
			ctx:=newPollingContext(n)
			got,err:=runNativeObjectBindings(ctx,src,in,DefaultLimits(1000),Permissions{AllowEmit:true},4,24,engine)
			ctx.cancel()
			if got!=(Result{})||!errors.Is(err,context.Canceled) {t.Fatal(engine,n,got,err)}
		}
	}
	var wg sync.WaitGroup
	for i:=0;i<32;i++ {
		wg.Add(1)
		go func(){
			defer wg.Done()
			for _,engine:=range []string{"reference","bytecode"} {
				got,err:=runNativeObjectBindings(context.Background(),"emit input_order.invoice.amount;",in,DefaultLimits(5),Permissions{AllowEmit:true},4,24,engine)
				if err!=nil||got!=(Result{Output:"42\n",Steps:5}) {t.Error(engine,got,err)}
			}
		}()
	}
	wg.Wait()
}
