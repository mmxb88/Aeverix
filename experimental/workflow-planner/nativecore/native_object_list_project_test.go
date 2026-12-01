package core

import (
	"context"
	"errors"
	"testing"
)

func projectFixture(t testing.TB) *nativeObjectList {
	t.Helper()
	s, rows := listFixture(t)
	b,_ := newNativeObjectBudget(16,60)
	l,e := newNativeObjectList(context.Background(),s,rows,b,listFuel(3))
	if e != nil { t.Fatal(e) }
	return l
}

func TestNativeObjectListProjectExact(t *testing.T) {
	l := projectFixture(t)
	b,_ := newNativeObjectBudget(13,54)
	cols := []nativeProjection{{"x",[]string{"a","n"}}}
	o,e := projectNativeObjectList(context.Background(),l,cols,b,listFuel(6))
	if e!=nil || o.schema.canonical!="{x:int;}" || o.nodes!=7 || o.bytes!=27 || *b!=(nativeObjectBudget{}) { t.Fatal(o,b,e) }
	for i,want:=range []int64{1,42,1} { row,_:=o.at(i); v,ok:=row.lookup("x"); if !ok||v!=want { t.Fatal(i,v,ok) } }
	if l.schema.canonical!="{a:{n:int;};b:{n:int;};}" { t.Fatal("source changed") }
	// Empty input still produces the derived schema and charges one list node.
	emptyBudget,_:=newNativeObjectBudget(1,0)
	empty,e:=newNativeObjectList(context.Background(),l.schema,nil,emptyBudget,listFuel(0));if e!=nil {t.Fatal(e)}
	b,_=newNativeObjectBudget(1,0)
	o,e=projectNativeObjectList(context.Background(),empty,cols,b,listFuel(0));if e!=nil||o.schema.canonical!="{x:int;}"||o.nodes!=1||*b!=(nativeObjectBudget{}) {t.Fatal(o,b,e)}
}

func TestNativeObjectListProjectAtomic(t *testing.T) {
	l:=projectFixture(t);cols:=[]nativeProjection{{"x",[]string{"a","n"}}}
	for _,tc:=range []struct{cols []nativeProjection; nodes,bytes,fuel int}{
		{cols,12,54,6},{cols,13,53,6},{cols,13,54,5},
		{nil,100,100,100}, {[]nativeProjection{{"x",[]string{"a"}}},100,100,100},
		{[]nativeProjection{{"x",[]string{"missing"}}},100,100,100},
		{[]nativeProjection{{"x",[]string{"a","n"}},{"x",[]string{"b","n"}}},100,100,100},
	} { b,_:=newNativeObjectBudget(tc.nodes,tc.bytes);before:=*b; if o,e:=projectNativeObjectList(context.Background(),l,tc.cols,b,listFuel(tc.fuel));o!=nil||e==nil||*b!=before {t.Fatal(tc,o,b,e)} }
	for n:=1;n<=10;n++ { b,_:=newNativeObjectBudget(13,54);before:=*b;ctx:=&replacementPollContext{Context:context.Background(),remaining:n};if o,e:=projectNativeObjectList(ctx,l,cols,b,listFuel(6));o!=nil||!errors.Is(e,context.Canceled)||*b!=before {t.Fatal(n,o,b,e)} }
}

func TestNativeObjectListSortStable(t *testing.T) {
	s,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"k","int",nil},{"id","int",nil}});if e!=nil {t.Fatal(e)}
	var rows []*nativeObject
	for i,k:=range []int64{2,1,2,1} {o,e:=newNativeObject([]nativeObjectField{{"k",k},{"id",int64(i)}});if e!=nil {t.Fatal(e)};rows=append(rows,o)}
	b,_:=newNativeObjectBudget(13,76)
	l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(4));if e!=nil {t.Fatal(e)}
	for _,tc:=range []struct{desc bool; order []int; fuel int}{{false,[]int{1,3,0,2},13},{true,[]int{0,2,1,3},12}} {
		b,_:=newNativeObjectBudget(13,76)
		o,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},tc.desc,b,listFuel(tc.fuel));if e!=nil||*b!=(nativeObjectBudget{}) {t.Fatal(tc,o,b,e)}
		for i,j:=range tc.order {x,_:=o.at(i);if x!=rows[j] {t.Fatal(i,j)}}
		for i,x:=range rows {y,_:=l.at(i);if y!=x {t.Fatal("source changed")}}
		b,_=newNativeObjectBudget(13,76);before:=*b
		if o,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},tc.desc,b,listFuel(tc.fuel-1));o!=nil||e==nil||*b!=before {t.Fatal(tc,o,b,e)}
	}
}

func TestNativeObjectListSortStringAndCancellation(t *testing.T) {
	s,_:=newNativeObjectSchema([]nativeObjectSchemaField{{"k","string",nil}})
	var rows []*nativeObject
	for _,k:=range []string{"é","a","z"} {o,e:=newNativeObject([]nativeObjectField{{"k",k}});if e!=nil {t.Fatal(e)};rows=append(rows,o)}
	b,_:=newNativeObjectBudget(7,7);l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));if e!=nil {t.Fatal(e)}
	b,_=newNativeObjectBudget(7,7);o,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},false,b,listFuel(9));if e!=nil||*b!=(nativeObjectBudget{}) {t.Fatal(o,b,e)}
	for i,j:=range []int{1,2,0} {x,_:=o.at(i);if x!=rows[j] {t.Fatal(i,j)}}
	for n:=1;n<=12;n++ { b,_:=newNativeObjectBudget(7,7);before:=*b;ctx:=&replacementPollContext{Context:context.Background(),remaining:n};if o,e:=sortNativeObjectList(ctx,l,[]string{"k"},false,b,listFuel(9));o!=nil||!errors.Is(e,context.Canceled)||*b!=before {t.Fatal(n,o,b,e)} }
	b,_=newNativeObjectBudget(7,6);before:=*b;if o,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},false,b,listFuel(9));o!=nil||e==nil||*b!=before {t.Fatal(o,b,e)}
}

func TestNativeObjectListProjectMultiple(t *testing.T) {
	l:=projectFixture(t)
	cols:=[]nativeProjection{{"z",[]string{"b","n"}},{"a",[]string{"a","n"}}}
	// Each row: 3 nodes, 18 bytes. Three new rows plus one list.
	b,_:=newNativeObjectBudget(19,108)
	o,e:=projectNativeObjectList(context.Background(),l,cols,b,listFuel(9))
	if e!=nil||o.schema.canonical!="{a:int;z:int;}"||*b!=(nativeObjectBudget{}) {t.Fatal(o,b,e)}
	for i,want:=range []int64{1,42,1} {row,_:=o.at(i);a,_:=row.lookup("a");z,_:=row.lookup("z");if a!=want||z!=int64(1) {t.Fatal(i,a,z)}}
}

func TestNativeObjectListSortWorstCase(t *testing.T) {
	s,_:=newNativeObjectSchema([]nativeObjectSchemaField{{"k","int",nil}})
	var rows []*nativeObject
	for i:=64;i>0;i-- {o,e:=newNativeObject([]nativeObjectField{{"k",int64(i)}});if e!=nil {t.Fatal(e)};rows=append(rows,o)}
	b,_:=newNativeObjectBudget(129,576)
	l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(64));if e!=nil {t.Fatal(e)}
	const fuel=64+64*63/2+64
	b,_=newNativeObjectBudget(129,576)
	o,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},false,b,listFuel(fuel));if e!=nil||*b!=(nativeObjectBudget{}) {t.Fatal(o,b,e)}
	for i:=0;i<64;i++ {row,_:=o.at(i);if row!=rows[63-i] {t.Fatal(i)}}
	b,_=newNativeObjectBudget(129,576);before:=*b
	if o,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},false,b,listFuel(fuel-1));o!=nil||e==nil||*b!=before {t.Fatal(o,b,e)}
	if o,e:=sortNativeObjectList(context.Background(),l,[]string{"missing"},false,b,listFuel(fuel));o!=nil||e==nil||*b!=before {t.Fatal(o,b,e)}
}
