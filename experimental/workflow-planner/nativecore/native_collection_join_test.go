package core

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"sync"
	"testing"
)

const languageJoinExample = "let a = object_list({k:1,v:7},{k:2,v:8}); "+
	"let b = object_list({k:2,w:20},{k:1,w:10},{k:1,w:11}); "+
	"let j = object_list_join(a,b,\"k\",\"k\"); "+
	"emit object_list_count(j); emit object_list_at(j,0).left.v; emit object_list_at(j,1).right.w; emit object_list_at(j,2).right.w;"

func TestNativeCollectionJoinExact(t *testing.T){
	// Inputs: 32 nodes/180 bytes; three new joined rows, then their
	// list: 43 nodes/270 bytes. Fuel: 24 input construction + 6 call
	// + 17 kernel (5 reads+6 pairs+3 builds+3 validation) + 21 outputs.
	want:=Result{"3\n7\n11\n20\n",68}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),languageJoinExample,nil,DefaultLimits(68),Permissions{AllowEmit:true},75,450,engine)
		if e!=nil||got!=want{t.Fatal(engine,got,e,want)}
		for _,lim:=range [][3]int{{67,75,450},{68,74,450},{68,75,449}}{
			got,e:=runNativeObjectBindings(context.Background(),languageJoinExample,nil,DefaultLimits(lim[0]),Permissions{AllowEmit:true},lim[1],lim[2],engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,lim,got,e)}
		}
	}
}

func TestNativeCollectionJoinKeysAndComposition(t *testing.T){
	for _,tc:=range []struct{src,want string}{
		{"let a = object_list({k:true},{k:false}); let b = object_list({id:false},{id:true}); let j = object_list_join(a,b,\"k\",\"id\"); emit object_list_at(j,0).right.id; emit object_list_at(j,1).right.id;","true\nfalse\n"},
		{"let a = object_list({n:{k:\"é\"}},{n:{k:\"a\"}}); let b = object_list({k:\"a\"},{k:\"é\"}); let j = object_list_join(a,b,\"n.k\",\"k\"); emit object_list_at(j,0).right.k; emit object_list_at(j,1).right.k;","é\na\n"},
		{"let a = object_list({k:1},{k:2}); let b = object_list({k:3}); let j = object_list_join(a,b,\"k\",\"k\"); emit object_list_count(j); emit object_list_nodes(j);","0\n1\n"},
		{"let a = object_list({k:1}); let b = object_list_filter(a,\"k\",2); let j = object_list_join(b,a,\"k\",\"k\"); emit object_list_count(j);","0\n"},
		{"let a = object_list({k:1},{k:2}); let b = object_list({k:2},{k:1}); let j = object_list_join(a,b,\"k\",\"k\"); let f = object_list_filter(j,\"right.k\",2); emit object_list_at(f,0).left.k;","2\n"},
	}{
		a,e:=runNativeObjectBindings(context.Background(),tc.src,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,"reference")
		b,f:=runNativeObjectBindings(context.Background(),tc.src,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,"bytecode")
		if e!=nil||f!=nil||a!=b||a.Output!=tc.want{t.Fatal(tc,a,e,b,f)}
	}
}

func TestNativeCollectionJoinRejects(t *testing.T){
	prefix:="let a = object_list({k:1}); let b = object_list({k:true}); "
	for _,suffix:=range []string{
		"let j = object_list_join(a,b,\"k\",\"k\");",
		"let j = object_list_join(a,1,\"k\",\"k\");",
		"let j = object_list_join(a,a,\"missing\",\"k\");",
		"let p = \"k\"; let j = object_list_join(a,a,p,\"k\");",
		"let j = object_list_join(a,a,\"k\",\"k\"); emit j;",
		"let j = object_list_join(a,a,\"k\",\"k\"); emit j == j;",
		"let j = object_list_join(a,a,\"k\",\"k\"); emit object_list_at(j,1).left.k;",
	}{
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(context.Background(),prefix+suffix,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,suffix,got,e)}
		}
	}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),languageJoinExample,nil,DefaultLimits(1000),Permissions{},75,450,engine)
		if got!=(Result{})||!errors.Is(e,ErrPermission){t.Fatal(engine,got,e)}
	}
}

func TestNativeCollectionJoinPublicBoundary(t *testing.T){
	for _,src:=range []string{
		"emit object_list_join(1,2,\"k\",\"k\");",
		"if false { emit object_list_join(1,2,\"k\",\"k\"); } emit 42;",
		"fn unused():int = object_list_join(1,2,\"k\",\"k\"); emit 42;",
		"emit (object_list_join)(1,2,\"k\",\"k\");",
	}{
		_,ce:=Check(src)
		p,pe:=Compile(src)
		if p!=nil||ce==nil||pe==nil||ce.Error()!=pe.Error()||!strings.Contains(pe.Error(),"private operation object_list_join"){t.Fatal(src,p,ce,pe)}
	}
	src:="fn wrapper(x:int):int = object_list_join(x); fn object_list_join(x:int):int = x+1; emit wrapper(41);"
	if _,e:=Check(src);e!=nil{t.Fatal(e)}
	p,e:=Compile(src)
	if e!=nil||p==nil{t.Fatal(p,e)}
	got,e:=p.Execute(100)
	if e!=nil||got.Output!="42\n"{t.Fatal(got,e)}
	for _,engine:=range []string{"reference","bytecode"}{
		r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(100),Permissions{AllowEmit:true},0,0,engine)
		if e!=nil||r!=got{t.Fatal(engine,r,e)}
	}
}

func TestNativeCollectionJoinLimitsAndAtomicity(t *testing.T){
	ctx:=context.Background()
	s:=schemaMust(t,nativeObjectSchemaField{"k","int",nil})
	makeList:=func(n int,same bool,offset int)*nativeObjectList{
		t.Helper()
		rows:=make([]*nativeObject,n)
		for i:=range rows{
			k:=int64(i+offset)
			if same{k=1}
			rows[i]=objectMust(t,nativeObjectField{"k",k})
		}
		b,e:=newNativeObjectBudget(4096,1<<20)
		if e!=nil{t.Fatal(e)}
		l,e:=newNativeObjectList(ctx,s,rows,b,func()error{return nil})
		if e!=nil{t.Fatal(e)}
		return l
	}
	fuel:=func(n int)func()error{return func()error{if n==0{return fmt.Errorf("instruction budget exhausted")};n--;return nil}}
	path:=[]string{"k"}
	a,z:=makeList(64,false,0),makeList(64,false,64)
	b,e:=newNativeObjectBudget(1,0)
	if e!=nil{t.Fatal(e)}
	o,e:=joinNativeObjectLists(ctx,a,z,path,path,b,fuel(4224))
	if e!=nil||o==nil||len(o.items)!=0||*b!=(nativeObjectBudget{}){t.Fatal(o,b,e)}
	b,_=newNativeObjectBudget(641,3456)
	o,e=joinNativeObjectLists(ctx,a,a,path,path,b,fuel(4352))
	if e!=nil||o==nil||len(o.items)!=64||*b!=(nativeObjectBudget{}){t.Fatal(o,b,e)}
	for _,lim:=range [][3]int{{640,3456,4352},{641,3455,4352},{641,3456,4351}}{
		b,_=newNativeObjectBudget(lim[0],lim[1]);before:=*b
		o,e:=joinNativeObjectLists(ctx,a,a,path,path,b,fuel(lim[2]))
		if o!=nil||e==nil||*b!=before{t.Fatal(lim,o,b,e)}
	}
	b,_=newNativeObjectBudget(4096,1<<20);before:=*b
	o,e=joinNativeObjectLists(ctx,makeList(9,true,0),makeList(8,true,0),path,path,b,fuel(1000))
	if o!=nil||e==nil||!strings.Contains(e.Error(),"item limit")||*b!=before{t.Fatal(o,b,e)}
	// Cancellation during the kernel must leave the cumulative debit unchanged.
	for n:=int64(1);n<=20;n++{
		poll:=newPollingContext(n)
		o,e:=joinNativeObjectLists(poll,a,a,path,path,b,fuel(5000))
		poll.cancel()
		if o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}
	}
}

func TestNativeCollectionJoinGeneratedConcurrent(t *testing.T){
	for n:=1;n<=8;n++{
		for m:=1;m<=8;m++{
			src:=fmt.Sprintf("let a = object_list(%s); let b = object_list(%s); let j = object_list_join(a,b,\"k\",\"k\"); emit object_list_count(j);",strings.TrimSuffix(strings.Repeat("{k:1},",n),","),strings.TrimSuffix(strings.Repeat("{k:1},",m),","))
			a,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(10000),Permissions{AllowEmit:true},4096,1<<20,"reference")
			b,f:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(10000),Permissions{AllowEmit:true},4096,1<<20,"bytecode")
			if e!=nil||f!=nil||a!=b||a.Output!=fmt.Sprintf("%d\n",n*m){t.Fatal(n,m,a,e,b,f)}
		}
	}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),languageJoinExample,nil,DefaultLimits(68),Permissions{AllowEmit:true},75,450,engine)
		if e!=nil||got!=(Result{"3\n7\n11\n20\n",68}){t.Error(engine,got,e);return}
	}}}()}
	wg.Wait()
}
