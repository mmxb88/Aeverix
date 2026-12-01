package core

import (
	"context"
	"errors"
	"fmt"
	"math/rand"
	"strings"
	"sync"
	"testing"
)

func adaptiveJoinFixtureKeys(n int,offset int)[]any{
	keys:=make([]any,n)
	for i:=range keys{keys[i]=int64(i+offset)}
	return keys
}

func TestNativeCollectionAdaptiveJoinSharedGate(t *testing.T){
	c,s:=adaptiveGroupControllerFixture(t)
	ctx:=withAdaptiveCollectionController(context.Background(),c)
	path:=[]string{"k"}
	l,r:=indexedJoinFixture(t,"int",adaptiveJoinFixtureKeys(8,0)),indexedJoinFixture(t,"int",adaptiveJoinFixtureKeys(16,0))
	if lease:=adaptiveJoinScratch(ctx,l,r,path,path);lease!=nil{lease();t.Fatal("initial lease")}
	enableAdaptiveGroupScratch(t,c,1)
	if lease:=adaptiveJoinScratch(context.Background(),l,r,path,path);lease!=nil{lease();t.Fatal("host absent")}
	short:=indexedJoinFixture(t,"int",adaptiveJoinFixtureKeys(7,0))
	if lease:=adaptiveJoinScratch(ctx,short,r,path,path);lease!=nil{lease();t.Fatal("small join")}
	bools:=make([]any,16);for i:=range bools{bools[i]=i%2==0}
	bl:=indexedJoinFixture(t,"bool",bools)
	if lease:=adaptiveJoinScratch(ctx,bl,bl,path,path);lease!=nil{lease();t.Fatal("bool join")}
	g:=adaptiveGroupScratch(ctx,r,path)
	if g==nil{t.Fatal("group lease")}
	if lease:=adaptiveJoinScratch(ctx,l,r,path,path);lease!=nil{lease();g();t.Fatal("separate pools")}
	g()
	j:=adaptiveJoinScratch(ctx,l,r,path,path)
	if j==nil{t.Fatal("join lease")}
	if lease:=adaptiveGroupScratch(ctx,r,path);lease!=nil{lease();j();t.Fatal("separate pools")}
	if got,e:=c.observe(4,ResourceSample{4,16<<20,true});e!=nil||got.allowScratch{j();t.Fatal(got,e)}
	j()
	if lease:=adaptiveJoinScratch(ctx,l,r,path,path);lease!=nil{lease();t.Fatal("pressure")}
	enableAdaptiveGroupScratch(t,c,5)
	j=adaptiveJoinScratch(ctx,l,r,path,path)
	if j==nil{t.Fatal("recovery")}
	s.Close()
	j()
	if lease:=adaptiveJoinScratch(ctx,l,r,path,path);lease!=nil{lease();t.Fatal("closed")}
}

func TestNativeCollectionAdaptiveJoinExactDifferential(t *testing.T){
	ctx:=context.Background()
	rng:=rand.New(rand.NewSource(911))
	path:=[]string{"k"}
	for _,typ:=range []string{"int","bool","string"}{
		for trial:=0;trial<150;trial++{
			keys:=func(n int)[]any{
				k:=make([]any,n)
				for i:=range k{
					v:=rng.Intn(7)
					switch typ{case "int":k[i]=int64(v-3);case "bool":k[i]=v%2==0;case "string":k[i]=[]string{"","a","é","🙂","z","b","中"}[v]}
				}
				return k
			}
			l,r:=indexedJoinFixture(t,typ,keys(rng.Intn(17))),indexedJoinFixture(t,typ,keys(rng.Intn(17)))
			b,_:=newNativeObjectBudget(4096,1<<20);initial:=*b
			left,used:=10000,0
			charge:=func()error{return debitAdaptiveFuel(ctx,&left,&used,1)}
			a,e:=joinNativeObjectLists(ctx,l,r,path,path,b,charge)
			wantFuel:=used
			left,used=wantFuel,0
			bulk:=func(n int)error{return debitAdaptiveFuel(ctx,&left,&used,n)}
			c:=initial
			z,f:=joinNativeObjectListsResourceIndexed(ctx,l,r,path,path,&c,func()error{return bulk(1)},bulk)
			if (e==nil)!=(f==nil)||c!=*b||used!=wantFuel{t.Fatal(typ,trial,e,f,c,b,used,wantFuel)}
			if e!=nil{
				if a!=nil||z!=nil||e.Error()!=f.Error(){t.Fatal(typ,trial,e,f)}
				continue
			}
			if a.schema.canonical!=z.schema.canonical||a.nodes!=z.nodes||a.bytes!=z.bytes||len(a.items)!=len(z.items){t.Fatal(typ,trial,a,z)}
			for i:=range a.items{for _,side:=range []string{"left","right"}{x,_:=a.items[i].lookup(side);y,_:=z.items[i].lookup(side);if x!=y{t.Fatal(typ,trial,i,side)}}}
			if wantFuel>0{
				left,used=wantFuel-1,0;c=initial
				z,f=joinNativeObjectListsResourceIndexed(ctx,l,r,path,path,&c,func()error{return bulk(1)},bulk)
				if z!=nil||f==nil||c!=initial{t.Fatal(typ,trial,z,f,c)}
			}
		}
	}
}

func TestNativeCollectionAdaptiveJoinLimits(t *testing.T){
	ctx:=context.Background();path:=[]string{"k"}
	l,r:=indexedJoinFixture(t,"int",adaptiveJoinFixtureKeys(64,0)),indexedJoinFixture(t,"int",adaptiveJoinFixtureKeys(64,64))
	for _,tc:=range []struct{r *nativeObjectList;fuel,nodes,bytes,rows int}{{r,4224,1,0,0},{l,4352,641,3456,64}}{
		for _,delta:=range []int{0,-1}{
			b,_:=newNativeObjectBudget(tc.nodes,tc.bytes);initial:=*b
			left,used:=tc.fuel+delta,0
			bulk:=func(n int)error{return debitAdaptiveFuel(ctx,&left,&used,n)}
			o,e:=joinNativeObjectListsResourceIndexed(ctx,l,tc.r,path,path,b,func()error{return bulk(1)},bulk)
			if delta==0{if e!=nil||o==nil||len(o.items)!=tc.rows||*b!=(nativeObjectBudget{})||used!=tc.fuel{t.Fatal(tc,o,e,b,used)}}else if o!=nil||e==nil||*b!=initial{t.Fatal(tc,o,e,b)}
		}
	}
	for _,lim:=range [][2]int{{640,3456},{641,3455}}{
		b,_:=newNativeObjectBudget(lim[0],lim[1]);initial:=*b
		left,used:=4352,0
		bulk:=func(n int)error{return debitAdaptiveFuel(ctx,&left,&used,n)}
		if o,e:=joinNativeObjectListsResourceIndexed(ctx,l,l,path,path,b,func()error{return bulk(1)},bulk);o!=nil||e==nil||*b!=initial{t.Fatal(lim,o,e,b)}
	}
	for n:=int64(1);n<=32;n++{
		p:=newPollingContext(n)
		b,_:=newNativeObjectBudget(4096,1<<20);initial:=*b
		left,used:=4352,0
		bulk:=func(n int)error{return debitAdaptiveFuel(p,&left,&used,n)}
		o,e:=joinNativeObjectListsResourceIndexed(p,l,l,path,path,b,func()error{return bulk(1)},bulk)
		p.cancel()
		if o!=nil||!errors.Is(e,context.Canceled)||*b!=initial{t.Fatal(n,o,e,b)}
	}
}

func TestNativeCollectionAdaptiveJoinLanguageConcurrent(t *testing.T){
	c,_:=adaptiveGroupControllerFixture(t)
	enableAdaptiveGroupScratch(t,c,1)
	rows:=make([]string,16)
	for i:=range rows{rows[i]=fmt.Sprintf("{k:%d}",i)}
	src:="let a = object_list("+strings.Join(rows,",")+"); let j = object_list_join(a,a,\"k\",\"k\"); emit object_list_count(j); emit object_list_at(j,15).right.k;"
	adaptive:=strings.ReplaceAll(src,"object_list_join(","object_list_join_adaptive(")
	grant:=Permissions{AllowEmit:true}
	want,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(10000),grant,4096,1<<20,"reference")
	if e!=nil||want.Output!="16\n15\n"{t.Fatal(want,e)}
	ctx:=withAdaptiveCollectionController(context.Background(),c)
	for _,host:=range []context.Context{context.Background(),ctx}{
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(host,adaptive,nil,DefaultLimits(want.Steps),grant,4096,1<<20,engine)
			if e!=nil||got!=want{t.Fatal(engine,got,e,want)}
			got,e=runNativeObjectBindings(host,adaptive,nil,DefaultLimits(want.Steps-1),grant,4096,1<<20,engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,got,e)}
		}
	}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(ctx,adaptive,nil,DefaultLimits(want.Steps),grant,4096,1<<20,engine)
		if e!=nil||got!=want{t.Error(engine,got,e,want);return}
	}}}()}
	wg.Wait()
	c.mu.Lock();busy:=c.scratchBusy;c.mu.Unlock()
	if busy{t.Fatal("leaked lease")}
	if got,e:=c.observe(4,ResourceSample{4,16<<20,true});e!=nil||got.allowScratch{t.Fatal(got,e)}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(ctx,adaptive,nil,DefaultLimits(want.Steps),grant,4096,1<<20,engine)
		if e!=nil||got!=want{t.Fatal(engine,got,e)}
	}
}

func TestNativeCollectionAdaptiveJoinBoundary(t *testing.T){
	for _,src:=range []string{"emit object_list_join_adaptive(1,2,\"k\",\"k\");","if false { emit object_list_join_adaptive(1,2,\"k\",\"k\"); } emit 42;","fn unused():int = object_list_join_adaptive(1,2,\"k\",\"k\"); emit 42;","emit (object_list_join_adaptive)(1,2,\"k\",\"k\");"}{
		_,ce:=Check(src);p,pe:=Compile(src)
		if p!=nil||ce==nil||pe==nil||ce.Error()!=pe.Error()||!strings.Contains(pe.Error(),"private operation object_list_join_adaptive"){t.Fatal(src,p,ce,pe)}
	}
	local:="fn wrapper(x:int):int = object_list_join_adaptive(x); fn object_list_join_adaptive(x:int):int = x+1; emit wrapper(41);"
	if _,e:=Check(local);e!=nil{t.Fatal(e)}
	p,e:=Compile(local);if e!=nil||p==nil{t.Fatal(p,e)}
	want,e:=p.Execute(100);if e!=nil||want.Output!="42\n"{t.Fatal(want,e)}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(context.Background(),local,nil,DefaultLimits(100),Permissions{AllowEmit:true},0,0,engine)
		if e!=nil||got!=want{t.Fatal(engine,got,e)}
		got,e=runNativeObjectBindings(context.Background(),strings.ReplaceAll(languageJoinExample,"object_list_join(","object_list_join_adaptive("),nil,DefaultLimits(1000),Permissions{},75,450,engine)
		if got!=(Result{})||!errors.Is(e,ErrPermission){t.Fatal(engine,got,e)}
	}
}
