package core

import (
	"context"
	"errors"
	"fmt"
	"math/rand"
	"sync"
	"testing"
)

// Transactional two-stage oracle. Ordinary independent filter/project calls
// commit separately; this wrapper deliberately rolls back both on failure.
func referenceFilterProject(ctx context.Context, l *nativeObjectList, path []string, target any, cols []nativeProjection, b *nativeObjectBudget, charge func() error) (*nativeObjectList,error) {
	trial := *b
	f, err := filterNativeObjectList(ctx,l,path,target,&trial,charge)
	if err != nil { return nil,err }
	o, err := projectNativeObjectList(ctx,f,cols,&trial,charge)
	if err != nil { return nil,err }
	if err := executionErr(ctx); err != nil { return nil,err }
	*b=trial
	return o,nil
}

func TestNativeObjectFusedProjectExact(t *testing.T) {
	l:=projectFixture(t)
	for _,tc:=range []struct{path []string;target int64; cols []nativeProjection; nodes,bytes,fuel,count int}{
		{[]string{"a","n"},1,[]nativeProjection{{"x",[]string{"a","n"}}},20,76,9,2},
		{[]string{"a","n"},99,[]nativeProjection{{"x",[]string{"a","n"}}},2,0,3,0},
		{[]string{"b","n"},1,[]nativeProjection{{"x",[]string{"a","n"}}},29,114,12,3},
		{[]string{"a","n"},1,[]nativeProjection{{"z",[]string{"b","n"}},{"a",[]string{"a","n"}}},24,112,11,2},
	}{
		b,_:=newNativeObjectBudget(tc.nodes,tc.bytes)
		used:=0
		o,e:=filterProjectNativeObjectList(context.Background(),l,tc.path,tc.target,tc.cols,b,func()error{used++;return nil})
		if e!=nil||len(o.items)!=tc.count||*b!=(nativeObjectBudget{})||used!=tc.fuel{t.Fatal(tc,o,b,e,used)}
		for _,lim:=range [][3]int{{tc.nodes-1,tc.bytes,tc.fuel},{tc.nodes,tc.bytes-1,tc.fuel},{tc.nodes,tc.bytes,tc.fuel-1}}{
			if lim[1]<0{continue}
			b,_:=newNativeObjectBudget(lim[0],lim[1]);before:=*b
			if o,e:=filterProjectNativeObjectList(context.Background(),l,tc.path,tc.target,tc.cols,b,listFuel(lim[2]));o!=nil||e==nil||*b!=before{t.Fatal(tc,lim,o,b,e)}
		}
	}
}

func TestNativeObjectFusedProjectDifferential(t *testing.T) {
	rng:=rand.New(rand.NewSource(7201))
	s,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"k","int",nil},{"v","string",nil}})
	if e!=nil{t.Fatal(e)}
	for trial:=0;trial<300;trial++{
		var rows []*nativeObject
		for i:=0;i<trial%65;i++{
			o,e:=newNativeObject([]nativeObjectField{{"k",int64(rng.Intn(6))},{"v",[]string{"","é","abc","界"}[rng.Intn(4)]}})
			if e!=nil{t.Fatal(e)};rows=append(rows,o)
		}
		b,_:=newNativeObjectBudget(4096,1<<20)
		l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(len(rows)))
		if e!=nil{t.Fatal(e)}
		target:=int64(rng.Intn(7))
		for _,cols:=range [][]nativeProjection{{{"x",[]string{"v"}}},{{"x",[]string{"v"}},{"y",[]string{"k"}}}}{
			for _,limited:=range []bool{false,true}{
				nodes,bytes,fuel:=4096,1<<20,1000
				if limited{nodes,bytes,fuel=rng.Intn(300),rng.Intn(800),rng.Intn(200)}
				b1,_:=newNativeObjectBudget(nodes,bytes);b2,_:=newNativeObjectBudget(nodes,bytes)
				left,right:=fuel,fuel
				tick:=func(n *int)func()error{return func()error{if *n==0{return fmt.Errorf("fuel exhausted")};*n=*n-1;return nil}}
				a,e:=referenceFilterProject(context.Background(),l,[]string{"k"},target,cols,b1,tick(&left))
				z,f:=filterProjectNativeObjectList(context.Background(),l,[]string{"k"},target,cols,b2,tick(&right))
				if (e==nil)!=(f==nil)||(e!=nil&&e.Error()!=f.Error())||*b1!=*b2||left!=right{t.Fatal(trial,limited,e,f,b1,b2,left,right)}
				if e!=nil{if a!=nil||z!=nil||*b1!=(nativeObjectBudget{nodes,bytes}){t.Fatal("partial output")};continue}
				if a.schema.canonical!=z.schema.canonical||a.nodes!=z.nodes||a.bytes!=z.bytes||len(a.items)!=len(z.items){t.Fatal("metadata")}
				for i,row:=range a.items{for _,col:=range cols{x,xok:=row.lookup(col.name);y,yok:=z.items[i].lookup(col.name);if x!=y||!xok||!yok{t.Fatal(trial,i,col.name,x,y)}}}
			}
		}
	}
}

func TestNativeObjectFusedProjectCancellationAndInvalid(t *testing.T) {
	l:=projectFixture(t);cols:=[]nativeProjection{{"x",[]string{"a","n"}}}
	for n:=1;n<=17;n++{
		b,_:=newNativeObjectBudget(20,76);before:=*b
		ctx:=&replacementPollContext{Context:context.Background(),remaining:n}
		if o,e:=filterProjectNativeObjectList(ctx,l,[]string{"a","n"},int64(1),cols,b,listFuel(9));o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}
	}
	for _,tc:=range []struct{path []string;target any;cols []nativeProjection}{
		{nil,int64(1),cols},{[]string{"a","n"},true,cols},{[]string{"a","n"},int64(1),nil},
		{[]string{"a","n"},int64(1),[]nativeProjection{{"x",[]string{"a"}}}},
		{[]string{"a","n"},int64(1),[]nativeProjection{{"x",[]string{"a","n"}},{"x",[]string{"b","n"}}}},
	}{
		b,_:=newNativeObjectBudget(100,1000);before:=*b
		if o,e:=filterProjectNativeObjectList(context.Background(),l,tc.path,tc.target,tc.cols,b,listFuel(100));o!=nil||e==nil||*b!=before{t.Fatal(tc,o,b,e)}
	}
}

func TestNativeObjectFusedProjectConcurrent(t *testing.T) {
	l:=projectFixture(t);cols:=[]nativeProjection{{"x",[]string{"a","n"}}}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{wg.Add(1);go func(){defer wg.Done();for j:=0;j<20;j++{
		b,_:=newNativeObjectBudget(20,76)
		o,e:=filterProjectNativeObjectList(context.Background(),l,[]string{"a","n"},int64(1),cols,b,listFuel(9))
		if e!=nil||len(o.items)!=2||*b!=(nativeObjectBudget{}){t.Error(o,b,e);return}
	}}()};wg.Wait()
}

func BenchmarkNativeObjectFusedProject(b *testing.B) {
	l:=projectFixture(b);cols:=[]nativeProjection{{"x",[]string{"a","n"}}}
	for _,tc:=range []struct{name string;run func(context.Context,*nativeObjectList,[]string,any,[]nativeProjection,*nativeObjectBudget,func()error)(*nativeObjectList,error)}{
		{"reference",referenceFilterProject},{"fused",filterProjectNativeObjectList},
	}{
		b.Run(tc.name,func(b *testing.B){b.ReportAllocs();for i:=0;i<b.N;i++{
			budget,_:=newNativeObjectBudget(20,76)
			o,e:=tc.run(context.Background(),l,[]string{"a","n"},int64(1),cols,budget,listFuel(9))
			if e!=nil||len(o.items)!=2||*budget!=(nativeObjectBudget{}){b.Fatal(o,budget,e)}
		}})
	}
}
