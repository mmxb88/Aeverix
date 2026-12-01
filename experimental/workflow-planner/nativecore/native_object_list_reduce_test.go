package core

import (
	"context"
	"errors"
	"fmt"
	"math"
	"strings"
	"testing"
)

func TestNativeObjectListReduceExact(t *testing.T) {
	s, rows := listFixture(t)
	b, _ := newNativeObjectBudget(16,60)
	l, err := newNativeObjectList(context.Background(),s,rows,b,listFuel(3))
	if err != nil { t.Fatal(err) }
	path := []string{"a","n"}
	for _, tc := range []struct{target int64; want, fuel int}{{1,0,1},{42,1,2},{99,-1,3}} {
		got, err := findNativeObjectList(context.Background(),l,path,tc.target,listFuel(tc.fuel))
		if err != nil || got != tc.want { t.Fatal(tc,got,err) }
		if got,err := findNativeObjectList(context.Background(),l,path,tc.target,listFuel(tc.fuel-1)); got != 0 || err == nil { t.Fatal("fuel",tc,got,err) }
	}
	for _, tc := range []struct{op string; want int64}{{"sum",44},{"min",1},{"max",42}} {
		got, err := reduceNativeObjectList(context.Background(),l,path,tc.op,listFuel(3))
		if err != nil || got != tc.want { t.Fatal(tc,got,err) }
		if got,err := reduceNativeObjectList(context.Background(),l,path,tc.op,listFuel(2)); got != 0 || err == nil { t.Fatal("fuel",tc,got,err) }
	}
	if *b != (nativeObjectBudget{}) { t.Fatal(b) }
}

func TestNativeObjectListReduceOverflowAndEmpty(t *testing.T) {
	s, err := newNativeObjectSchema([]nativeObjectSchemaField{{"x","int",nil}})
	if err != nil { t.Fatal(err) }
	for _, values := range [][]int64{{math.MaxInt64,1,-1},{math.MinInt64,-1,1},{math.MinInt64,math.MaxInt64},{-9,-2,-5},{}} {
		var rows []*nativeObject
		for _, x := range values { o,e:=newNativeObject([]nativeObjectField{{"x",x}}); if e!=nil {t.Fatal(e)}; rows=append(rows,o) }
		b,_:=newNativeObjectBudget(100,1000)
		l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(len(rows)));if e!=nil {t.Fatal(e)}
		got,e:=reduceNativeObjectList(context.Background(),l,[]string{"x"},"sum",listFuel(len(rows)))
		if len(values)==3 && (values[0]==math.MaxInt64 || values[0]==math.MinInt64) {
			if got!=0 || e==nil || !strings.Contains(e.Error(),"overflow") {t.Fatal(values,got,e)}
		} else { var want int64; for _, x:=range values {want+=x}; if got!=want||e!=nil {t.Fatal(values,got,e)} }
		for _, op:=range []string{"min","max"} {
			got,e:=reduceNativeObjectList(context.Background(),l,[]string{"x"},op,listFuel(len(rows)))
			if len(values)==0 {if got!=0||e==nil {t.Fatal(op,got,e)};continue}
			want:=values[0];for _,x:=range values {if op=="min" {want=min(want,x)} else {want=max(want,x)}}
			if got!=want||e!=nil {t.Fatal(values,op,got,e)}
		}
		if len(values)==0 {if got,e:=findNativeObjectList(context.Background(),l,[]string{"x"},int64(1),listFuel(0));got!=-1||e!=nil {t.Fatal(got,e)}}
	}
}

func TestNativeObjectListReduceRejectionsAndCancellation(t *testing.T) {
	s,rows:=listFixture(t);b,_:=newNativeObjectBudget(16,60)
	l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));if e!=nil {t.Fatal(e)}
	for _,path:=range [][]string{nil,{"a"},{"a","missing"},{"a.n"}} {
		if got,e:=findNativeObjectList(context.Background(),l,path,int64(1),listFuel(3));got!=0||e==nil {t.Fatal(path,got,e)}
		if got,e:=reduceNativeObjectList(context.Background(),l,path,"sum",listFuel(3));got!=0||e==nil {t.Fatal(path,got,e)}
	}
	if got,e:=findNativeObjectList(context.Background(),l,[]string{"a","n"},true,listFuel(3));got!=0||e==nil {t.Fatal(got,e)}
	if got,e:=reduceNativeObjectList(context.Background(),l,[]string{"a","n"},"avg",listFuel(3));got!=0||e==nil {t.Fatal(got,e)}
	for n:=1;n<=5;n++ {
		ctx:=&replacementPollContext{Context:context.Background(),remaining:n}
		if got,e:=reduceNativeObjectList(ctx,l,[]string{"a","n"},"sum",listFuel(3));got!=0||!errors.Is(e,context.Canceled) {t.Fatal(n,got,e)}
		ctx=&replacementPollContext{Context:context.Background(),remaining:n}
		if got,e:=findNativeObjectList(ctx,l,[]string{"a","n"},int64(99),listFuel(3));got!=0||!errors.Is(e,context.Canceled) {t.Fatal(n,got,e)}
	}
	ctx,cancel:=context.WithCancel(context.Background());defer cancel()
	if got,e:=findNativeObjectList(ctx,l,[]string{"a","n"},int64(1),func()error{cancel();return nil});got!=0||!errors.Is(e,context.Canceled) {t.Fatal(got,e)}
}

func TestNativeObjectListAggregateBoundaries(t *testing.T) {
	var childFields []nativeObjectField;var childTypes []nativeObjectSchemaField
	for i:=0;i<10;i++ {name:=fmt.Sprintf("f%d",i);childFields=append(childFields,nativeObjectField{name,true});childTypes=append(childTypes,nativeObjectSchemaField{name,"bool",nil})}
	child,e:=newNativeObject(childFields);if e!=nil {t.Fatal(e)}
	cs,e:=newNativeObjectSchema(childTypes);if e!=nil {t.Fatal(e)}
	var fields []nativeObjectField;var types []nativeObjectSchemaField
	for i:=0;i<8;i++ {name:=fmt.Sprintf("c%d",i);fields=append(fields,nativeObjectField{name,child});types=append(types,nativeObjectSchemaField{name,"object",cs})}
	o,e:=newNativeObject(fields);if e!=nil||o.nodes!=89 {t.Fatal(o,e)}
	s,e:=newNativeObjectSchema(types);if e!=nil {t.Fatal(e)}
	ss,e:=newNativeObjectSchema([]nativeObjectSchemaField{{"x","string",nil}});if e!=nil {t.Fatal(e)}
	large,e:=newNativeObject([]nativeObjectField{{"x",strings.Repeat("a",maxObjectBytes-1)}});if e!=nil {t.Fatal(e)}
	empty,e:=newNativeObject(nil);if e!=nil {t.Fatal(e)};es,e:=newNativeObjectSchema(nil);if e!=nil {t.Fatal(e)}
	for _,tc:=range []struct{o *nativeObject;s *nativeObjectSchema;n int}{{o,s,23},{large,ss,4},{empty,es,64}} {
		for _,n:=range []int{tc.n,tc.n+1} {
			rows:=make([]*nativeObject,n);for i:=range rows {rows[i]=tc.o}
			b,_:=newNativeObjectBudget(4096,1<<20);before:=*b
			l,e:=newNativeObjectList(context.Background(),tc.s,rows,b,listFuel(n))
			if n==tc.n {if e!=nil||l.nodes!=1+n*tc.o.nodes||l.bytes!=n*tc.o.bytes||b.nodesLeft!=before.nodesLeft-l.nodes||b.bytesLeft!=before.bytesLeft-l.bytes {t.Fatal(n,l,b,e)}} else if l!=nil||e==nil||*b!=before {t.Fatal(n,l,b,e)}
		}
	}
}
