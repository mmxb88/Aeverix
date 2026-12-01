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

func indexedJoinSource(src string) string {
	return strings.ReplaceAll(src,"object_list_join(","object_list_join_indexed(")
}

func TestNativeCollectionIndexedJoinExact(t *testing.T) {
	src:=indexedJoinSource(languageJoinExample)
	// 2*(2+3)+3*3=19 kernel ticks, versus 17 for reference.
	// All non-kernel ticks and logical object charges remain unchanged.
	want:=Result{"3\n7\n11\n20\n",70}
	for _,engine:=range []string{"reference","bytecode"}{
		r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(70),Permissions{AllowEmit:true},75,450,engine)
		if e!=nil||r!=want{t.Fatal(engine,r,e,want)}
		for _,lim:=range [][3]int{{69,75,450},{70,74,450},{70,75,449}}{
			r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(lim[0]),Permissions{AllowEmit:true},lim[1],lim[2],engine)
			if r!=(Result{})||e==nil{t.Fatal(engine,lim,r,e)}
		}
		r,e=runNativeObjectBindings(context.Background(),languageJoinExample,nil,DefaultLimits(68),Permissions{AllowEmit:true},75,450,engine)
		if e!=nil||r!=(Result{"3\n7\n11\n20\n",68}){t.Fatal("reference changed",engine,r,e)}
		r,e=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(1000),Permissions{},75,450,engine)
		if r!=(Result{})||!errors.Is(e,ErrPermission){t.Fatal(engine,r,e)}
	}
}

func indexedJoinFixture(t testing.TB,typ string,keys []any)*nativeObjectList{
	t.Helper()
	s,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"k",typ,nil}})
	if e!=nil{t.Fatal(e)}
	rows:=make([]*nativeObject,len(keys))
	for i,k:=range keys{
		rows[i],e=newNativeObject([]nativeObjectField{{"k",k}})
		if e!=nil{t.Fatal(e)}
	}
	b,e:=newNativeObjectBudget(4096,1<<20)
	if e!=nil{t.Fatal(e)}
	l,e:=newNativeObjectList(context.Background(),s,rows,b,func()error{return nil})
	if e!=nil{t.Fatal(e)}
	return l
}

func indexedJoinFuel(n int)func()error{
	return func()error{if n<=0{return fmt.Errorf("instruction budget exhausted")};n--;return nil}
}

func TestNativeCollectionIndexedJoinDifferential(t *testing.T){
	rng:=rand.New(rand.NewSource(831))
	for _,typ:=range []string{"int","bool","string"}{
		for trial:=0;trial<150;trial++{
			keys:=func(n int)[]any{
				x:=make([]any,n)
				for i:=range x{
					k:=rng.Intn(5)
					switch typ{case "int":x[i]=int64(k-2);case "bool":x[i]=k%2==0;case "string":x[i]=[]string{"","é","a","b","🙂"}[k]}
				}
				return x
			}
			l,r:=indexedJoinFixture(t,typ,keys(rng.Intn(10))),indexedJoinFixture(t,typ,keys(rng.Intn(10)))
			b,_:=newNativeObjectBudget(4096,1<<20)
			c:=*b
			a,e:=joinNativeObjectLists(context.Background(),l,r,[]string{"k"},[]string{"k"},b,indexedJoinFuel(10000))
			z,f:=joinNativeObjectListsIndexed(context.Background(),l,r,[]string{"k"},[]string{"k"},&c,indexedJoinFuel(10000))
			if (e==nil)!=(f==nil)||*b!=c{t.Fatal(typ,trial,e,f,b,c)}
			if e!=nil{
				if a!=nil||z!=nil||e.Error()!=f.Error(){t.Fatal(typ,trial,a,e,z,f)}
				continue
			}
			if a.schema.canonical!=z.schema.canonical||a.nodes!=z.nodes||a.bytes!=z.bytes||len(a.items)!=len(z.items){t.Fatal(typ,trial,a,z)}
			for i:=range a.items{
				for _,side:=range []string{"left","right"}{
					x,_:=a.items[i].lookup(side);y,_:=z.items[i].lookup(side)
					if x!=y{t.Fatal(typ,trial,i,side)}
				}
			}
		}
	}
}

func TestNativeCollectionIndexedJoinLimits(t *testing.T){
	keys,other:=make([]any,64),make([]any,64)
	for i:=range keys{keys[i]=int64(i);other[i]=int64(i+64)}
	l,r:=indexedJoinFixture(t,"int",keys),indexedJoinFixture(t,"int",other)
	path:=[]string{"k"}
	ctx:=context.Background()
	for _,tc:=range []struct{right *nativeObjectList;fuel,nodes,bytes,count int}{{r,256,1,0,0},{l,448,641,3456,64}}{
		b,_:=newNativeObjectBudget(tc.nodes,tc.bytes)
		o,e:=joinNativeObjectListsIndexed(ctx,l,tc.right,path,path,b,indexedJoinFuel(tc.fuel))
		if e!=nil||o==nil||len(o.items)!=tc.count||*b!=(nativeObjectBudget{}){t.Fatal(tc,o,b,e)}
		b,_=newNativeObjectBudget(tc.nodes,tc.bytes);before:=*b
		if o,e:=joinNativeObjectListsIndexed(ctx,l,tc.right,path,path,b,indexedJoinFuel(tc.fuel-1));o!=nil||e==nil||*b!=before{t.Fatal(tc,o,b,e)}
	}
	for _,lim:=range [][2]int{{640,3456},{641,3455}}{
		b,_:=newNativeObjectBudget(lim[0],lim[1]);before:=*b
		if o,e:=joinNativeObjectListsIndexed(ctx,l,l,path,path,b,indexedJoinFuel(448));o!=nil||e==nil||*b!=before{t.Fatal(lim,o,b,e)}
	}
	same:=make([]any,9);for i:=range same{same[i]=int64(1)}
	a,z:=indexedJoinFixture(t,"int",same),indexedJoinFixture(t,"int",same[:8])
	b,_:=newNativeObjectBudget(4096,1<<20);before:=*b
	if o,e:=joinNativeObjectListsIndexed(ctx,a,z,path,path,b,indexedJoinFuel(1000));o!=nil||e==nil||!strings.Contains(e.Error(),"item limit")||*b!=before{t.Fatal(o,b,e)}
	for n:=int64(1);n<=31;n++{
		poll:=newPollingContext(n)
		o,e:=joinNativeObjectListsIndexed(poll,l,l,path,path,b,indexedJoinFuel(448))
		poll.cancel()
		if o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}
	}
}

func TestNativeCollectionIndexedJoinPublicAndTypes(t *testing.T){
	for _,src:=range []string{
		"emit object_list_join_indexed(1,2,\"k\",\"k\");",
		"if false { emit object_list_join_indexed(1,2,\"k\",\"k\"); } emit 42;",
		"fn unused():int = object_list_join_indexed(1,2,\"k\",\"k\"); emit 42;",
		"emit (object_list_join_indexed)(1,2,\"k\",\"k\");",
	}{
		_,ce:=Check(src);p,pe:=Compile(src)
		if p!=nil||ce==nil||pe==nil||ce.Error()!=pe.Error()||!strings.Contains(pe.Error(),"private operation object_list_join_indexed"){t.Fatal(src,p,ce,pe)}
	}
	local:="fn wrapper(x:int):int = object_list_join_indexed(x); fn object_list_join_indexed(x:int):int = x+1; emit wrapper(41);"
	if _,e:=Check(local);e!=nil{t.Fatal(e)}
	p,e:=Compile(local);if e!=nil||p==nil{t.Fatal(p,e)}
	want,e:=p.Execute(100);if e!=nil||want.Output!="42\n"{t.Fatal(want,e)}
	for _,engine:=range []string{"reference","bytecode"}{
		r,e:=runNativeObjectBindings(context.Background(),local,nil,DefaultLimits(100),Permissions{AllowEmit:true},0,0,engine)
		if e!=nil||r!=want{t.Fatal(engine,r,e)}
		for _,suffix:=range []string{
			"let j = object_list_join_indexed(a,b,\"k\",\"k\");",
			"let j = object_list_join_indexed(a,a,\"missing\",\"k\");",
			"let k = \"k\"; let j = object_list_join_indexed(a,a,k,\"k\");",
			"let j = object_list_join_indexed(a,a,\"k\",\"k\"); emit j;",
		}{
			r,e:=runNativeObjectBindings(context.Background(),"let a = object_list({k:1}); let b = object_list({k:true}); "+suffix,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
			if r!=(Result{})||e==nil{t.Fatal(engine,suffix,r,e)}
		}
	}
}

func TestNativeCollectionIndexedJoinConcurrent(t *testing.T){
	src:=indexedJoinSource(languageJoinExample)
	var wg sync.WaitGroup
	for i:=0;i<32;i++{
		wg.Add(1)
		go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
			r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(70),Permissions{AllowEmit:true},75,450,engine)
			if e!=nil||r!=(Result{"3\n7\n11\n20\n",70}){t.Error(engine,r,e);return}
		}}}()
	}
	wg.Wait()
}

// New comparison only, never rerun a historical benchmark. The immutable
// fixtures are prepared outside timing. Each invocation has a fresh budget.
func BenchmarkNativeCollectionIndexedJoinNew(b *testing.B){
	for _,n:=range []int{4,64}{
		for _,matched:=range []bool{false,true}{
			keys,other:=make([]any,n),make([]any,n)
			for i:=range keys{keys[i]=int64(i);other[i]=int64(i+n);if matched{other[i]=keys[i]}}
			l,r:=indexedJoinFixture(b,"int",keys),indexedJoinFixture(b,"int",other)
			path:=[]string{"k"}
			for _,indexed:=range []bool{false,true}{
				b.Run(fmt.Sprintf("n%d_match%t_indexed%t",n,matched,indexed),func(b *testing.B){
					b.ReportAllocs()
					for i:=0;i<b.N;i++{
						budget:=nativeObjectBudget{nodesLeft:4096,bytesLeft:1<<20}
						var out *nativeObjectList
						var e error
						if indexed{out,e=joinNativeObjectListsIndexed(context.Background(),l,r,path,path,&budget,func()error{return nil})}else{out,e=joinNativeObjectLists(context.Background(),l,r,path,path,&budget,func()error{return nil})}
						if e!=nil||out==nil||matched&&len(out.items)!=n||!matched&&len(out.items)!=0{b.Fatal(out,e)}
					}
				})
			}
		}
	}
}
