package core

import (
	"context"
	"errors"
	"math"
	"sync"
	"testing"
)

func TestNativeObjectListGroupExact(t *testing.T) {
	l := projectFixture(t)
	for _, tc := range []struct{ sum []string; nodes, bytes int; schema string }{
		{nil, 13, 96, "{count:int;key:int;}"},
		{[]string{"b","n"}, 17, 140, "{count:int;key:int;sum:int;}"},
	} {
		b, _ := newNativeObjectBudget(tc.nodes, tc.bytes)
		o, err := groupNativeObjectList(context.Background(), l, []string{"a","n"}, tc.sum, b, listFuel(9))
		if err != nil || o.schema.canonical != tc.schema || *b != (nativeObjectBudget{}) || len(o.items) != 2 { t.Fatal(o,b,err) }
		for i, key := range []int64{1,42} {
			row, _ := o.at(i)
			k, _ := row.lookup("key"); c, _ := row.lookup("count"); sum, found := row.lookup("sum")
			if k != key || c != int64(2-i) || found != (len(tc.sum)>0) || found && sum != c { t.Fatal(i,k,c,sum,found) }
		}
		for _, limits := range [][3]int{{tc.nodes-1,tc.bytes,9},{tc.nodes,tc.bytes-1,9},{tc.nodes,tc.bytes,8}} {
			b, _ := newNativeObjectBudget(limits[0],limits[1]); before := *b
			if o,e := groupNativeObjectList(context.Background(),l,[]string{"a","n"},tc.sum,b,listFuel(limits[2])); o!=nil || e==nil || *b!=before { t.Fatal(limits,o,b,e) }
		}
	}
}

func TestNativeObjectListGroupTypesAndEmpty(t *testing.T) {
	s, _ := newNativeObjectSchema([]nativeObjectSchemaField{{"k","bool",nil},{"s","string",nil},{"v","int",nil}})
	var rows []*nativeObject
	for i, k := range []bool{true,false,true} {
		o,e := newNativeObject([]nativeObjectField{{"k",k},{"s",[]string{"é","a","é"}[i]},{"v",int64(i+1)}}); if e!=nil {t.Fatal(e)}; rows=append(rows,o)
	}
	b,_:=newNativeObjectBudget(100,1000); l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3)); if e!=nil {t.Fatal(e)}
	for _,tc:=range []struct{path string; keys []any}{{"k",[]any{true,false}},{"s",[]any{"é","a"}}} {
		b,_:=newNativeObjectBudget(100,1000)
		o,e:=groupNativeObjectList(context.Background(),l,[]string{tc.path},[]string{"v"},b,listFuel(9)); if e!=nil {t.Fatal(e)}
		for i,k:=range tc.keys {r,_:=o.at(i);v,_:=r.lookup("key");sum,_:=r.lookup("sum");if v!=k||sum!=int64(4-2*i){t.Fatal(v,sum)}}
	}
	b,_=newNativeObjectBudget(1,0); l,e=newNativeObjectList(context.Background(),s,nil,b,listFuel(0));if e!=nil {t.Fatal(e)}
	b,_=newNativeObjectBudget(1,0);o,e:=groupNativeObjectList(context.Background(),l,[]string{"k"},[]string{"v"},b,listFuel(0));if e!=nil||o.schema.canonical!="{count:int;key:bool;sum:int;}"||len(o.items)!=0||*b!=(nativeObjectBudget{}) {t.Fatal(o,b,e)}
}

func TestNativeObjectListGroupRejectAndCancel(t *testing.T) {
	l:=projectFixture(t)
	for _,tc:=range []struct{key,sum []string}{{nil,nil},{[]string{"a"},nil},{[]string{"missing"},nil},{[]string{"a","n"},[]string{"b"}}} {
		b,_:=newNativeObjectBudget(100,1000);before:=*b
		if o,e:=groupNativeObjectList(context.Background(),l,tc.key,tc.sum,b,listFuel(100));o!=nil||e==nil||*b!=before {t.Fatal(tc,o,b,e)}
	}
	for n:=1;n<=13;n++ {b,_:=newNativeObjectBudget(17,140);before:=*b;ctx:=&replacementPollContext{Context:context.Background(),remaining:n};if o,e:=groupNativeObjectList(ctx,l,[]string{"a","n"},[]string{"b","n"},b,listFuel(9));o!=nil||!errors.Is(e,context.Canceled)||*b!=before {t.Fatal(n,o,b,e)}}
	s,_:=newNativeObjectSchema([]nativeObjectSchemaField{{"k","bool",nil},{"v","int",nil}})
	for _, values:=range [][]int64{{math.MaxInt64,1,-1},{math.MinInt64,-1,1}} {
		var rows []*nativeObject;for _,v:=range values {o,e:=newNativeObject([]nativeObjectField{{"k",true},{"v",v}});if e!=nil{t.Fatal(e)};rows=append(rows,o)}
		b,_:=newNativeObjectBudget(100,1000);l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));if e!=nil{t.Fatal(e)};before:=*b
		if o,e:=groupNativeObjectList(context.Background(),l,[]string{"k"},[]string{"v"},b,listFuel(100));o!=nil||e==nil||e.Error()!="integer overflow"||*b!=before {t.Fatal(o,b,e)}
	}
}

func TestNativeObjectListGroupWorstCaseAndConcurrent(t *testing.T) {
	s,_:=newNativeObjectSchema([]nativeObjectSchemaField{{"k","int",nil}})
	var rows []*nativeObject;for i:=63;i>=0;i-- {o,e:=newNativeObject([]nativeObjectField{{"k",int64(i)}});if e!=nil{t.Fatal(e)};rows=append(rows,o)}
	b,_:=newNativeObjectBudget(129,576);l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(64));if e!=nil{t.Fatal(e)}
	const fuel=64+64*63/2+64+64
	b,_=newNativeObjectBudget(385,3072);o,e:=groupNativeObjectList(context.Background(),l,[]string{"k"},nil,b,listFuel(fuel));if e!=nil||*b!=(nativeObjectBudget{})||len(o.items)!=64{t.Fatal(o,b,e)}
	for i,r:=range o.items{k,_:=r.lookup("key");c,_:=r.lookup("count");if k!=int64(63-i)||c!=int64(1){t.Fatal(i,k,c)}}
	b,_=newNativeObjectBudget(385,3072);before:=*b;if o,e:=groupNativeObjectList(context.Background(),l,[]string{"k"},nil,b,listFuel(fuel-1));o!=nil||e==nil||*b!=before{t.Fatal(o,b,e)}
	small:=projectFixture(t);var wg sync.WaitGroup
	for i:=0;i<32;i++ {wg.Add(1);go func(){defer wg.Done();for j:=0;j<20;j++{b,_:=newNativeObjectBudget(17,140);o,e:=groupNativeObjectList(context.Background(),small,[]string{"a","n"},[]string{"b","n"},b,listFuel(9));if e!=nil||len(o.items)!=2||*b!=(nativeObjectBudget{}){t.Error(o,b,e);return}}}()};wg.Wait()
}
