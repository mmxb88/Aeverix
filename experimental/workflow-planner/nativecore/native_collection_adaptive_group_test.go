package core

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"sync"
	"testing"
)

func adaptiveGroupControllerFixture(t *testing.T)(*sharedResourceController,*Scheduler){
	t.Helper()
	s,e:=NewScheduler(4)
	if e!=nil{t.Fatal(e)}
	t.Cleanup(s.Close)
	c,e:=newSharedResourceController(s,&BoundCache{},4,16,8)
	if e!=nil{t.Fatal(e)}
	return c,s
}

func enableAdaptiveGroupScratch(t *testing.T,c *sharedResourceController,start uint64){
	t.Helper()
	for id:=start;id<start+3;id++{
		got,e:=c.observe(id,ResourceSample{4,256<<20,true})
		if e!=nil{t.Fatal(got,e)}
		if id==start+2&&!got.allowScratch{t.Fatal(got)}
	}
}

func TestNativeCollectionAdaptiveGroupGate(t *testing.T){
	c,s:=adaptiveGroupControllerFixture(t)
	keys:=make([]any,16);for i:=range keys{keys[i]=int64(i)}
	l:=optimizedTransformFixture(t,"int",keys)
	small:=optimizedTransformFixture(t,"int",keys[:15])
	bools:=make([]any,16);for i:=range bools{bools[i]=i%2==0}
	bl:=optimizedTransformFixture(t,"bool",bools)
	ctx:=withAdaptiveCollectionController(context.Background(),c)
	if release:=adaptiveGroupScratch(ctx,l,[]string{"k"});release!=nil{release();t.Fatal("initial scratch allowed")}
	enableAdaptiveGroupScratch(t,c,1)
	for _,item:=range []*nativeObjectList{small,bl}{
		if release:=adaptiveGroupScratch(ctx,item,[]string{"k"});release!=nil{release();t.Fatal("small or bool scratch")}
	}
	if release:=adaptiveGroupScratch(context.Background(),l,[]string{"k"});release!=nil{release();t.Fatal("unbound host scratch")}
	release:=adaptiveGroupScratch(ctx,l,[]string{"k"})
	if release==nil{t.Fatal("expected scratch")}
	if other:=adaptiveGroupScratch(ctx,l,[]string{"k"});other!=nil{other();release();t.Fatal("double scratch")}
	if got,e:=c.observe(4,ResourceSample{4,16<<20,true});e!=nil||got.allowScratch{release();t.Fatal(got,e)}
	release()
	if other:=adaptiveGroupScratch(ctx,l,[]string{"k"});other!=nil{other();t.Fatal("pressure scratch")}
	enableAdaptiveGroupScratch(t,c,5)
	release=adaptiveGroupScratch(ctx,l,[]string{"k"})
	if release==nil{t.Fatal("recovery")}
	s.Close()
	release()
	if other:=adaptiveGroupScratch(ctx,l,[]string{"k"});other!=nil{other();t.Fatal("closed scratch")}
}

func TestNativeCollectionAdaptiveGroupFuelParity(t *testing.T){
	ctx:=context.Background()
	for n:=0;n<=64;n++{
		for _,distinct:=range []int{1,3,64}{
			keys:=make([]any,n);for i:=range keys{keys[i]=int64(i%distinct)}
			l:=optimizedTransformFixture(t,"int",keys)
			for _,sum:=range [][]string{nil,{"v"}}{
				remaining,used:=10000,0
				charge:=func()error{return debitAdaptiveFuel(ctx,&remaining,&used,1)}
				b,_:=newNativeObjectBudget(4096,1<<20);initial:=*b
				want,e:=groupNativeObjectList(ctx,l,[]string{"k"},sum,b,charge)
				if e!=nil{t.Fatal(n,distinct,e)}
				fuel:=used
				for _,indexed:=range []bool{false,true}{
					left,steps:=fuel,0
					bulk:=func(k int)error{return debitAdaptiveFuel(ctx,&left,&steps,k)}
					budget:=initial
					got,e:=groupNativeObjectListResourceAdaptive(ctx,l,[]string{"k"},sum,&budget,func()error{return bulk(1)},bulk,indexed)
					if e!=nil||got==nil||budget!=*b||steps!=fuel||left!=0||got.nodes!=want.nodes||got.bytes!=want.bytes||got.schema.canonical!=want.schema.canonical||len(got.items)!=len(want.items){t.Fatal(n,distinct,indexed,got,e,steps,fuel)}
					for i:=range got.items{for _,field:=range []string{"key","count","sum"}{a,aok:=got.items[i].lookup(field);z,zok:=want.items[i].lookup(field);if aok!=zok||a!=z{t.Fatal(i,field,a,z)}}}
					if fuel>0{
						left,steps=fuel-1,0;budget=initial
						got,e=groupNativeObjectListResourceAdaptive(ctx,l,[]string{"k"},sum,&budget,func()error{return bulk(1)},bulk,indexed)
						if got!=nil||e==nil||budget!=initial{t.Fatal(n,distinct,indexed,got,e,budget)}
					}
				}
			}
		}
	}
}

func TestNativeCollectionAdaptiveGroupLanguage(t *testing.T){
	c,_:=adaptiveGroupControllerFixture(t)
	enableAdaptiveGroupScratch(t,c,1)
	rows:=make([]string,32)
	for i:=range rows{rows[i]=fmt.Sprintf("{k:%d,v:%d}",i%8,i)}
	src:="let xs = object_list("+strings.Join(rows,",")+"); let g = object_list_group_sum(xs,\"k\",\"v\"); emit object_list_count(g); emit object_list_at(g,0).sum;"
	adaptive:=strings.ReplaceAll(src,"object_list_group_sum(","object_list_group_sum_adaptive(")
	ctx:=withAdaptiveCollectionController(context.Background(),c)
	want,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(10000),Permissions{AllowEmit:true},4096,1<<20,"reference")
	if e!=nil||want.Output!="8\n48\n"{t.Fatal(want,e)}
	for _,engine:=range []string{"reference","bytecode"}{
		for _,host:=range []context.Context{context.Background(),ctx}{
			got,e:=runNativeObjectBindings(host,adaptive,nil,DefaultLimits(want.Steps),Permissions{AllowEmit:true},4096,1<<20,engine)
			if e!=nil||got!=want{t.Fatal(engine,got,e,want)}
			got,e=runNativeObjectBindings(host,adaptive,nil,DefaultLimits(want.Steps-1),Permissions{AllowEmit:true},4096,1<<20,engine)
			if got!=(Result{})||e==nil{t.Fatal(engine,got,e)}
		}
	}
	if got,e:=c.observe(4,ResourceSample{4,16<<20,true});e!=nil||got.allowScratch{t.Fatal(got,e)}
	for _,engine:=range []string{"reference","bytecode"}{
		got,e:=runNativeObjectBindings(ctx,adaptive,nil,DefaultLimits(want.Steps),Permissions{AllowEmit:true},4096,1<<20,engine)
		if e!=nil||got!=want{t.Fatal(engine,got,e)}
	}
}

func TestNativeCollectionAdaptiveGroupBoundary(t *testing.T){
	for _,name:=range []string{"object_list_group_adaptive","object_list_group_sum_adaptive"}{
		for _,src:=range []string{fmt.Sprintf("emit %s(1);",name),fmt.Sprintf("if false { emit %s(1); } emit 42;",name),fmt.Sprintf("fn unused():int = %s(1); emit 42;",name)}{
			_,ce:=Check(src);p,pe:=Compile(src)
			if p!=nil||ce==nil||pe==nil||ce.Error()!=pe.Error()||!strings.Contains(pe.Error(),"private operation "+name){t.Fatal(src,p,ce,pe)}
		}
		src:=fmt.Sprintf("fn wrapper(x:int):int = %s(x); fn %s(x:int):int = x+1; emit wrapper(41);",name,name)
		if _,e:=Check(src);e!=nil{t.Fatal(e)}
		p,e:=Compile(src);if e!=nil||p==nil{t.Fatal(p,e)}
		want,e:=p.Execute(100);if e!=nil||want.Output!="42\n"{t.Fatal(want,e)}
		for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(100),Permissions{AllowEmit:true},0,0,engine)
			if e!=nil||got!=want{t.Fatal(engine,got,e)}
		}
	}
}

func TestNativeCollectionAdaptiveGroupCancellationConcurrent(t *testing.T){
	c,_:=adaptiveGroupControllerFixture(t)
	enableAdaptiveGroupScratch(t,c,1)
	keys:=make([]any,64);for i:=range keys{keys[i]=int64(i)}
	l:=optimizedTransformFixture(t,"int",keys)
	for n:=int64(1);n<=32;n++{
		p:=newPollingContext(n)
		b,_:=newNativeObjectBudget(4096,1<<20);before:=*b
		left,used:=10000,0
		bulk:=func(k int)error{return debitAdaptiveFuel(p,&left,&used,k)}
		got,e:=groupNativeObjectListResourceAdaptive(p,l,[]string{"k"},nil,b,func()error{return bulk(1)},bulk,true)
		p.cancel()
		if got!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,got,e)}
	}
	ctx:=withAdaptiveCollectionController(context.Background(),c)
	src:="let xs = object_list("+strings.TrimSuffix(strings.Repeat("{k:1},",16),",")+"); let g = object_list_group_adaptive(xs,\"k\"); emit object_list_at(g,0).count;"
	want,e:=runNativeObjectBindings(ctx,src,nil,DefaultLimits(10000),Permissions{AllowEmit:true},4096,1<<20,"reference")
	if e!=nil||want.Output!="16\n"{t.Fatal(want,e)}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{
		wg.Add(1)
		go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
			got,e:=runNativeObjectBindings(ctx,src,nil,DefaultLimits(want.Steps),Permissions{AllowEmit:true},4096,1<<20,engine)
			if e!=nil||got!=want{t.Error(engine,got,e,want);return}
		}}}()
	}
	wg.Wait()
	c.mu.Lock();busy:=c.scratchBusy;c.mu.Unlock()
	if busy{t.Fatal("leaked scratch lease")}
}
