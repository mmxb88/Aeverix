package core

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"sync"
	"testing"
)

const collectionLanguageExample = "let xs = object_list({v:1},{v:2}); emit object_list_count(xs); emit object_list_at(xs,1).v; emit object_list_nodes(xs);"

func TestNativeCollectionLanguageExact(t *testing.T){
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),collectionLanguageExample,nil,DefaultLimits(19),Permissions{AllowEmit:true},9,36,engine)
		if e!=nil||got!=(Result{"2\n2\n5\n",19}){t.Fatal(engine,got,e)}
		for _,lim:=range [][3]int{{18,9,36},{19,8,36},{19,9,35}}{
			got,e:=runNativeObjectBindings(context.Background(),collectionLanguageExample,nil,DefaultLimits(lim[0]),Permissions{AllowEmit:true},lim[1],lim[2],engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,lim,got,e)}
		}
	}
}

func TestNativeCollectionLanguageRejections(t *testing.T){
	for _,src:=range []string{
		"let x = object_list();",
		"let x = object_list(1);",
		"let x = object_list({v:1},{v:true});",
		"let x = object_list({v:1}); emit x;",
		"let x = object_list({v:1}); emit x == x;",
		"let x = object_list({v:1}); let y = {a:x};",
		"let x = object_list({v:1}); let y = object_list(x);",
		"let x = object_list({v:1}); emit object_list_at(x,true).v;",
		"let x = object_list({v:1}); emit object_list_at(x,1).v;",
		"let x = object_list({v:1}); emit object_list_at(x,-1).v;",
		"let x = object_list({v:1}); emit object_list_at(x,9223372036854775807).v;",
		"emit object_list_count({v:1});",
		"let x = object_list("+strings.Repeat("{v:1},",64)+"{v:1});",
	}{
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,src,got,e)}
		}
	}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),collectionLanguageExample,nil,DefaultLimits(100),Permissions{},9,36,engine)
		if got!=(Result{})||!errors.Is(e,ErrPermission){t.Fatal(engine,got,e)}
	}
	// No new names are globally reserved. Public programs cannot call the
	// private builtin without defining a local function of the same name.
	if _,e:=Check("emit object_list_count(1);");e==nil{t.Fatal("public collection enabled")}
	if _,e:=Compile("emit object_list_count(1);");e==nil{t.Fatal("public compilation enabled")}
}

func TestNativeCollectionLanguageParity(t *testing.T){
	for n:=1;n<=64;n++{
		rows:=strings.TrimSuffix(strings.Repeat("{v:1},",n),",")
		src:=fmt.Sprintf("let xs = object_list(%s); emit object_list_count(xs); emit object_list_at(xs,%d).v; emit object_list_nodes(xs);",rows,n-1)
		fuel:=13+3*n
		nodes,bytes:=4*n+1,18*n
		want:=Result{fmt.Sprintf("%d\n1\n%d\n",n,2*n+1),fuel}
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(fuel),Permissions{AllowEmit:true},nodes,bytes,engine)
			if e!=nil||got!=want{t.Fatal(n,engine,got,e,want)}
		}
	}
	// Nested schema and aliasing; no extra object charge for reading a row.
	src:="let a = {nested:{v:7}}; let xs = object_list(a,a); emit object_list_at(xs,0).nested.v;"
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(100),Permissions{AllowEmit:true},12,54,engine)
		if e!=nil||got.Output!="7\n"{t.Fatal(engine,got,e)}
	}
}

func TestNativeCollectionLanguageCancelConcurrent(t *testing.T){
	src:="let xs = object_list({v:1},{v:2}); emit object_list_at(xs,0).v; repeat 100 { assert true; }"
	for _,engine:=range []string{"reference","bytecode"}{
		for _,n:=range []int64{1,4,10,20,40,100}{
			ctx:=newPollingContext(n)
			got,e:=runNativeObjectBindings(ctx,src,nil,DefaultLimits(1000),Permissions{AllowEmit:true},9,36,engine)
			ctx.cancel()
			if got!=(Result{})||!errors.Is(e,context.Canceled){t.Fatal(engine,n,got,e)}
		}
	}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),collectionLanguageExample,nil,DefaultLimits(19),Permissions{AllowEmit:true},9,36,engine)
		if e!=nil||got!=(Result{"2\n2\n5\n",19}){t.Error(engine,got,e);return}
	}}}()}
	wg.Wait()
}
