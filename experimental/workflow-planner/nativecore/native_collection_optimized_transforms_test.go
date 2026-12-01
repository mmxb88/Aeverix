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

func optimizedTransformSource(src string) string {
	return strings.NewReplacer("object_list_sort(","object_list_sort_binary(","object_list_group(","object_list_group_indexed(","object_list_group_sum(","object_list_group_sum_indexed(").Replace(src)
}

func TestNativeCollectionOptimizedTransformsExact(t *testing.T){
	src:=optimizedTransformSource(transformExample)
	for _,engine:=range []string{"reference","bytecode"}{
		r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(67),Permissions{AllowEmit:true},50,320,engine)
		if e!=nil||r!=(Result{"2\n2\n9\n1\n",67}){t.Fatal(engine,r,e)}
		for _,lim:=range [][3]int{{66,50,320},{67,49,320},{67,50,319}}{
			r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(lim[0]),Permissions{AllowEmit:true},lim[1],lim[2],engine)
			if r!=(Result{})||e==nil{t.Fatal(engine,lim,r,e)}
		}
		r,e=runNativeObjectBindings(context.Background(),transformExample,nil,DefaultLimits(66),Permissions{AllowEmit:true},50,320,engine)
		if e!=nil||r!=(Result{"2\n2\n9\n1\n",66}){t.Fatal("reference changed",engine,r,e)}
		count:="let a = object_list({k:true},{k:false},{k:true}); let g = object_list_group_indexed(a,\"k\"); emit object_list_at(g,0).count; emit object_list_at(g,1).key;"
		r,e=runNativeObjectBindings(context.Background(),count,nil,DefaultLimits(100),Permissions{AllowEmit:true},4096,1<<20,engine)
		if e!=nil||r.Output!="2\nfalse\n"{t.Fatal(engine,r,e)}
	}
}

func optimizedTransformFixture(t *testing.T,typ string,keys []any)*nativeObjectList{
	t.Helper()
	s,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"k",typ,nil},{"v","int",nil}})
	if e!=nil{t.Fatal(e)}
	rows:=make([]*nativeObject,len(keys))
	for i,k:=range keys{
		rows[i],e=newNativeObject([]nativeObjectField{{"k",k},{"v",int64(i)-int64(len(keys)/2)}})
		if e!=nil{t.Fatal(e)}
	}
	b,e:=newNativeObjectBudget(4096,1<<20)
	if e!=nil{t.Fatal(e)}
	l,e:=newNativeObjectList(context.Background(),s,rows,b,func()error{return nil})
	if e!=nil{t.Fatal(e)}
	return l
}

func optimizedFuel(n int)func()error{
	return func()error{if n<=0{return fmt.Errorf("instruction budget exhausted")};n--;return nil}
}

func TestNativeCollectionOptimizedTransformsDifferential(t *testing.T){
	rng:=rand.New(rand.NewSource(521))
	ctx:=context.Background()
	for _,typ:=range []string{"int","bool","string"}{
		for trial:=0;trial<200;trial++{
			keys:=make([]any,rng.Intn(65))
			for i:=range keys{
				k:=rng.Intn(13)
				switch typ{case "int":keys[i]=int64(k-6);case "bool":keys[i]=k%2==0;case "string":keys[i]=[]string{"","a","é","🙂","b"}[k%5]}
			}
			l:=optimizedTransformFixture(t,typ,keys)
			if typ!="bool"{
				for _,descending:=range []bool{false,true}{
					b,_:=newNativeObjectBudget(4096,1<<20);c:=*b
					a,e:=sortNativeObjectList(ctx,l,[]string{"k"},descending,b,optimizedFuel(10000))
					z,f:=sortNativeObjectListBinary(ctx,l,[]string{"k"},descending,&c,optimizedFuel(10000))
					if e!=nil||f!=nil||*b!=c||len(a.items)!=len(z.items)||a.schema.canonical!=z.schema.canonical||a.nodes!=z.nodes||a.bytes!=z.bytes{t.Fatal(typ,trial,e,f,b,c)}
					for i:=range a.items{if a.items[i]!=z.items[i]{t.Fatal("stable order",typ,trial,i)}}
				}
			}
			for _,sum:=range [][]string{nil,{"v"}}{
				b,_:=newNativeObjectBudget(4096,1<<20);c:=*b
				a,e:=groupNativeObjectList(ctx,l,[]string{"k"},sum,b,optimizedFuel(10000))
				z,f:=groupNativeObjectListIndexed(ctx,l,[]string{"k"},sum,&c,optimizedFuel(10000))
				if e!=nil||f!=nil||*b!=c||len(a.items)!=len(z.items)||a.schema.canonical!=z.schema.canonical||a.nodes!=z.nodes||a.bytes!=z.bytes{t.Fatal(typ,trial,e,f,b,c)}
				for i:=range a.items{
					for _,field:=range []string{"key","count","sum"}{
						x,xok:=a.items[i].lookup(field);y,yok:=z.items[i].lookup(field)
						if xok!=yok||x!=y{t.Fatal(typ,trial,i,field,x,y)}
					}
				}
			}
		}
	}
}

func TestNativeCollectionOptimizedTransformsLimits(t *testing.T){
	ctx:=context.Background()
	keys:=make([]any,64)
	for i:=range keys{keys[i]=int64(64-i)}
	l:=optimizedTransformFixture(t,"int",keys)
	// Each two-int row has 3 nodes and 18 bytes. New list 193/1152.
	for _,tc:=range []struct{fuel int;binary bool}{{2144,false},{506,true}}{
		b,_:=newNativeObjectBudget(193,1152)
		fn:=sortNativeObjectList
		if tc.binary{fn=sortNativeObjectListBinary}
		o,e:=fn(ctx,l,[]string{"k"},false,b,optimizedFuel(tc.fuel))
		if e!=nil||o==nil||len(o.items)!=64||*b!=(nativeObjectBudget{}){t.Fatal(tc,o,b,e)}
		for i:=range o.items{if o.items[i]!=l.items[63-i]{t.Fatal(i)}}
		for _,lim:=range [][3]int{{tc.fuel-1,193,1152},{tc.fuel,192,1152},{tc.fuel,193,1151}}{
			b,_:=newNativeObjectBudget(lim[1],lim[2]);before:=*b
			if o,e:=fn(ctx,l,[]string{"k"},false,b,optimizedFuel(lim[0]));o!=nil||e==nil||*b!=before{t.Fatal(tc,lim,o,b,e)}
		}
	}
	// 64 unique int keys: count row 3 nodes, 24 bytes;
	// constructed rows + list: 385 nodes and 3072 bytes.
	for _,tc:=range []struct{fuel int;indexed bool}{{2208,false},{256,true}}{
		fn:=groupNativeObjectList
		if tc.indexed{fn=groupNativeObjectListIndexed}
		b,_:=newNativeObjectBudget(385,3072)
		o,e:=fn(ctx,l,[]string{"k"},nil,b,optimizedFuel(tc.fuel))
		if e!=nil||o==nil||len(o.items)!=64||*b!=(nativeObjectBudget{}){t.Fatal(tc,o,b,e)}
		for i:=range o.items{k,_:=o.items[i].lookup("key");n,_:=o.items[i].lookup("count");if k!=keys[i]||n!=int64(1){t.Fatal(i,k,n)}}
		for _,lim:=range [][3]int{{tc.fuel-1,385,3072},{tc.fuel,384,3072},{tc.fuel,385,3071}}{
			b,_:=newNativeObjectBudget(lim[1],lim[2]);before:=*b
			if o,e:=fn(ctx,l,[]string{"k"},nil,b,optimizedFuel(lim[0]));o!=nil||e==nil||*b!=before{t.Fatal(tc,lim,o,b,e)}
		}
	}
	for n:=int64(1);n<=32;n++{
		b,_:=newNativeObjectBudget(4096,1<<20);before:=*b
		p:=newPollingContext(n)
		o,e:=sortNativeObjectListBinary(p,l,[]string{"k"},false,b,optimizedFuel(506));p.cancel()
		if o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}
		p=newPollingContext(n)
		o,e=groupNativeObjectListIndexed(p,l,[]string{"k"},nil,b,optimizedFuel(256));p.cancel()
		if o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}
	}
}

func TestNativeCollectionOptimizedTransformsBoundary(t *testing.T){
	for _,name:=range []string{"object_list_sort_binary","object_list_group_indexed","object_list_group_sum_indexed"}{
		for _,src:=range []string{fmt.Sprintf("emit %s(1);",name),fmt.Sprintf("if false { emit %s(1); } emit 42;",name),fmt.Sprintf("fn unused():int = %s(1); emit 42;",name),fmt.Sprintf("emit (%s)(1);",name)}{
			_,ce:=Check(src);p,pe:=Compile(src)
			if p!=nil||ce==nil||pe==nil||ce.Error()!=pe.Error()||!strings.Contains(pe.Error(),"private operation "+name){t.Fatal(src,p,ce,pe)}
		}
		src:=fmt.Sprintf("fn wrapper(x:int):int = %s(x); fn %s(x:int):int = x+1; emit wrapper(41);",name,name)
		if _,e:=Check(src);e!=nil{t.Fatal(e)}
		p,e:=Compile(src);if e!=nil||p==nil{t.Fatal(p,e)}
		want,e:=p.Execute(100);if e!=nil||want.Output!="42\n"{t.Fatal(want,e)}
		for _,engine:=range []string{"reference","bytecode"}{
			r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(100),Permissions{AllowEmit:true},0,0,engine)
			if e!=nil||r!=want{t.Fatal(engine,r,e)}
		}
	}
	for _,engine:=range []string{"reference","bytecode"}{
		for _,src:=range []string{
			"let a = object_list({k:true}); let s = object_list_sort_binary(a,\"k\",false);",
			"let a = object_list({k:1}); let p = \"k\"; let g = object_list_group_indexed(a,p);",
			"let a = object_list({k:true}); let g = object_list_group_sum_indexed(a,\"k\",\"k\");",
			"let a = object_list({k:1,v:9223372036854775807},{k:1,v:1}); let g = object_list_group_sum_indexed(a,\"k\",\"v\");",
			"let a = object_list({k:1}); let g = object_list_group_indexed(a,\"k\"); emit g;",
		}{
			r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(1000),Permissions{AllowEmit:true},4096,1<<20,engine)
			if r!=(Result{})||e==nil{t.Fatal(engine,src,r,e)}
		}
		r,e:=runNativeObjectBindings(context.Background(),optimizedTransformSource(transformExample),nil,DefaultLimits(1000),Permissions{},50,320,engine)
		if r!=(Result{})||!errors.Is(e,ErrPermission){t.Fatal(engine,r,e)}
	}
}

func TestNativeCollectionOptimizedTransformsConcurrent(t *testing.T){
	src:=optimizedTransformSource(transformExample)
	var wg sync.WaitGroup
	for i:=0;i<32;i++{
		wg.Add(1)
		go func(){defer wg.Done();for j:=0;j<10;j++{for _,engine:=range []string{"reference","bytecode"}{
			r,e:=runNativeObjectBindings(context.Background(),src,nil,DefaultLimits(67),Permissions{AllowEmit:true},50,320,engine)
			if e!=nil||r!=(Result{"2\n2\n9\n1\n",67}){t.Error(engine,r,e);return}
		}}}()
	}
	wg.Wait()
}
