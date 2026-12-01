package core

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"sync"
	"testing"
)

const transformFixture = "let xs = object_list({k:1,v:7},{k:2,v:9},{k:1,v:2}); "
const transformExample = transformFixture+
	"let f = object_list_filter(xs,\"k\",1); "+
	"let s = object_list_sort(f,\"v\",false); "+
	"let g = object_list_group_sum(xs,\"k\",\"v\"); "+
	"emit object_list_count(f); emit object_list_at(s,0).v; emit object_list_at(g,0).sum; emit object_list_at(g,1).count;"

func TestNativeCollectionTransformsExact(t *testing.T) {
	for _,engine:=range []string{"reference","bytecode"}{
		// Full cumulative cost: 50 nodes and 320 logical bytes.
		const nodes,bytes=50,320
		got,e:=runNativeObjectBindings(context.Background(),transformExample,nil,DefaultLimits(66),Permissions{AllowEmit:true},nodes,bytes,engine)
		if e!=nil||got!=(Result{"2\n2\n9\n1\n",66}){t.Fatal(engine,got,e)}
		for _,lim:=range [][3]int{{65,nodes,bytes},{66,nodes-1,bytes},{66,nodes,bytes-1}}{
			r,e:=runNativeObjectBindings(context.Background(),transformExample,nil,DefaultLimits(lim[0]),Permissions{AllowEmit:true},lim[1],lim[2],engine)
			if r!=(Result{})||e==nil{t.Fatal(engine,lim,r,e)}
		}
	}
}

func TestNativeCollectionTransformsParity(t *testing.T) {
	for n:=1;n<=32;n++{
		var rows []string
		for i:=0;i<n;i++{rows=append(rows,fmt.Sprintf("{k:%d,v:%d}",i%3,n-i))}
		src:="let xs = object_list("+strings.Join(rows,",")+"); "+
			"let f = object_list_filter(xs,\"k\",0); "+
			"let s = object_list_sort(f,\"v\",false); "+
			"let g = object_list_group_sum(xs,\"k\",\"v\"); "+
			"emit object_list_count(f); emit object_list_at(s,0).v; emit object_list_at(g,0).sum;"
		m:=(n+2)/3
		sum:=0
		for i:=0;i<n;i+=3{sum+=n-i}
		want:=fmt.Sprintf("%d\n%d\n%d\n",m,n-3*(m-1),sum)
		a,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(10000),Permissions{AllowEmit:true},4096,1<<20,"reference")
		z,f:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(10000),Permissions{AllowEmit:true},4096,1<<20,"bytecode")
		if e!=nil||f!=nil||a!=z||a.Output!=want{t.Fatal(n,a,e,z,f,want)}
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(a.Steps-1),Permissions{AllowEmit:true},4096,1<<20,engine)
			if got!=(Result{})||e==nil{t.Fatal(n,engine,got,e)}
		}
	}
}

func TestNativeCollectionTransformsReject(t *testing.T) {
	for _,suffix:=range []string{
		"let p = \"k\"; let y = object_list_filter(xs,p,1);",
		"let y = object_list_filter(xs,\"k\",true);",
		"let y = object_list_filter(xs,\"missing\",1);",
		"let y = object_list_sort(xs,\"v\",1);",
		"let y = object_list_sort(xs,\"v..x\",true);",
		"let y = object_list_group_sum(xs,\"k\",\"missing\");",
		"let y = object_list_group(xs,\"k\"); emit object_list_at(y,0).sum;",
		"let y = object_list_filter(xs,\"k\",99); emit object_list_at(y,0).v;",
	}{
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(context.Background(),transformFixture+suffix,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,suffix,got,e)}
		}
	}
	for _,engine:=range []string{"reference","bytecode"}{
		src:="let xs = object_list({k:1,v:9223372036854775807},{k:1,v:1}); let g = object_list_group_sum(xs,\"k\",\"v\");"
		got,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
		if got!=(Result{})||e==nil||!strings.Contains(e.Error(),"integer overflow"){t.Fatal(engine,got,e)}
	}
	if _,e:=Check("emit object_list_group(1,\"x\");");e==nil{t.Fatal("public transform enabled")}
}

func TestNativeCollectionTransformsCancelConcurrent(t *testing.T) {
	for _,engine:=range []string{"reference","bytecode"}{
		for _,n:=range []int64{1,10,30,80}{
			ctx:=newPollingContext(n)
			got,e:=runNativeObjectBindings(ctx,transformExample+" repeat 100 {assert true;}",nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
			ctx.cancel()
			if got!=(Result{})||!errors.Is(e,context.Canceled){t.Fatal(engine,n,got,e)}
		}
	}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),transformExample,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
		if e!=nil||got.Output!="2\n2\n9\n1\n"{t.Error(engine,got,e);return}
	}}}()}
	wg.Wait()
}
