package core

import (
 "context"
 "errors"
 "strings"
 "sync"
 "testing"
)

func TestNativeObjectListJoinExact(t *testing.T) {
 l:=projectFixture(t); path:=[]string{"a","n"}
 b,_:=newNativeObjectBudget(111,490)
 out,e:=joinNativeObjectLists(context.Background(),l,l,path,path,b,listFuel(25))
 if e!=nil || len(out.items)!=5 || out.nodes!=56 || out.bytes!=245 || *b!=(nativeObjectBudget{}) {t.Fatal(out,b,e)}
 for i,p:=range [][2]int{{0,0},{0,2},{1,1},{2,0},{2,2}} {a,_:=out.items[i].lookup("left");z,_:=out.items[i].lookup("right");if a!=l.items[p[0]]||z!=l.items[p[1]]{t.Fatal(i,a,z)}}
 for _,lim:=range [][3]int{{110,490,25},{111,489,25},{111,490,24}} {b,_:=newNativeObjectBudget(lim[0],lim[1]);before:=*b;if o,e:=joinNativeObjectLists(context.Background(),l,l,path,path,b,listFuel(lim[2]));o!=nil||e==nil||*b!=before{t.Fatal(lim,o,b,e)}}
}

func joinScalarFixture(t testing.TB, typ string, values []any) *nativeObjectList {
 t.Helper();s,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"k",typ,nil}});if e!=nil{t.Fatal(e)}
 var rows []*nativeObject;for _,v:=range values {o,e:=newNativeObject([]nativeObjectField{{"k",v}});if e!=nil{t.Fatal(e)};rows=append(rows,o)}
 b,_:=newNativeObjectBudget(4096,1<<20);l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(len(rows)));if e!=nil{t.Fatal(e)};return l
}

func TestNativeObjectListJoinTypesEmpty(t *testing.T) {
 path:=[]string{"k"};ctx:=context.Background()
 for _,tc:=range []struct{typ string; a,z []any}{{"bool",[]any{true,false},[]any{false,true}},{"string",[]any{"é","a"},[]any{"a","é"}},{"int",[]any{int64(1),int64(2)},[]any{int64(2),int64(1)}}} {
  a:=joinScalarFixture(t,tc.typ,tc.a);z:=joinScalarFixture(t,tc.typ,tc.z);b,_:=newNativeObjectBudget(100,1000)
  o,e:=joinNativeObjectLists(ctx,a,z,path,path,b,listFuel(12));if e!=nil||len(o.items)!=2{t.Fatal(tc,o,e)}
  for i:=0;i<2;i++{x,_:=o.items[i].lookup("left","k");y,_:=o.items[i].lookup("right","k");if x!=tc.a[i]||x!=y{t.Fatal(x,y)}}
 }
 a:=joinScalarFixture(t,"int",[]any{int64(1)});z:=joinScalarFixture(t,"int",nil);b,_:=newNativeObjectBudget(1,0)
 o,e:=joinNativeObjectLists(ctx,a,z,path,path,b,listFuel(1));if e!=nil||len(o.items)!=0||o.schema.canonical!="{left:{k:int;};right:{k:int;};}"||*b!=(nativeObjectBudget{}){t.Fatal(o,b,e)}
 b,_=newNativeObjectBudget(100,1000);before:=*b
 for _,p:=range [][]string{nil,{"missing"},{"k.x"}} {if o,e:=joinNativeObjectLists(ctx,a,z,p,path,b,listFuel(100));o!=nil||e==nil||*b!=before{t.Fatal(p,o,b,e)}}
 wrong:=joinScalarFixture(t,"bool",[]any{true});if o,e:=joinNativeObjectLists(ctx,a,wrong,path,path,b,listFuel(100));o!=nil||e==nil||*b!=before{t.Fatal(o,b,e)}
}

func TestNativeObjectListJoinLimits(t *testing.T) {
 ctx:=context.Background();path:=[]string{"k"}
 vals:=make([]any,64);other:=make([]any,64);for i:=range vals{vals[i]=int64(i);other[i]=int64(i+64)}
 a:=joinScalarFixture(t,"int",vals);z:=joinScalarFixture(t,"int",other)
 // Worst-case comparison scan with no output: 128 key reads + 4096 pairs.
 b,_:=newNativeObjectBudget(1,0);o,e:=joinNativeObjectLists(ctx,a,z,path,path,b,listFuel(4224));if e!=nil||len(o.items)!=0||*b!=(nativeObjectBudget{}){t.Fatal(o,b,e)}
 b,_=newNativeObjectBudget(1,0);before:=*b;if o,e:=joinNativeObjectLists(ctx,a,z,path,path,b,listFuel(4223));o!=nil||e==nil||*b!=before{t.Fatal(o,b,e)}
 // 64 matches accepted at exact budget, one extra match rejects atomically.
 b,_=newNativeObjectBudget(641,3456);o,e=joinNativeObjectLists(ctx,a,a,path,path,b,listFuel(4352));if e!=nil||len(o.items)!=64||*b!=(nativeObjectBudget{}){t.Fatal(o,b,e)}
 b,_=newNativeObjectBudget(4096,1<<20);before=*b
 // All-equal 9x8 -> 72 matches. Reject the 65th, no truncation.
 same:=make([]any,9);for i:=range same{same[i]=int64(1)};a=joinScalarFixture(t,"int",same);z=joinScalarFixture(t,"int",same[:8])
 if o,e:=joinNativeObjectLists(ctx,a,z,path,path,b,listFuel(1000));o!=nil||e==nil||!strings.Contains(e.Error(),"item limit")||*b!=before{t.Fatal(o,b,e)}
 // Individual output row byte ceiling, despite each input being valid.
 a=joinScalarFixture(t,"string",[]any{strings.Repeat("a",maxObjectBytes-1)})
 if o,e:=joinNativeObjectLists(ctx,a,a,path,path,b,listFuel(100));o!=nil||e==nil||!strings.Contains(e.Error(),"logical limit")||*b!=before{t.Fatal(o,b,e)}
}

func TestNativeObjectListJoinCancellationConcurrent(t *testing.T) {
 l:=projectFixture(t);path:=[]string{"a","n"}
 // entry + 6 reads + 9 comparisons + 5 builds + constructor entry + 5 rows + constructor final + final = 29 polls.
 for n:=1;n<=29;n++ {b,_:=newNativeObjectBudget(111,490);before:=*b;ctx:=&replacementPollContext{Context:context.Background(),remaining:n};if o,e:=joinNativeObjectLists(ctx,l,l,path,path,b,listFuel(25));o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}}
 var wg sync.WaitGroup;for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();for j:=0;j<20;j++{b,_:=newNativeObjectBudget(111,490);o,e:=joinNativeObjectLists(context.Background(),l,l,path,path,b,listFuel(25));if e!=nil||len(o.items)!=5||*b!=(nativeObjectBudget{}){t.Error(o,b,e);return}}}()};wg.Wait()
}
