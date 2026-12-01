package core

import (
	"context"
	"errors"
	"strings"
	"sync"
	"testing"
)

func listFuel(n int) func() error {
	return func() error {
		if n == 0 { return errors.New("fuel exhausted") }
		n--
		return nil
	}
}

func listFixture(t testing.TB) (*nativeObjectSchema, []*nativeObject) {
	t.Helper()
	a, s := replacementFixture(t)
	b, _ := newNativeObjectBudget(7,29)
	z, err := replaceNativeObjectPath(context.Background(), a, s, []string{"a","n"}, int64(42), b)
	if err != nil { t.Fatal(err) }
	return s, []*nativeObject{a,z,a}
}

func TestNativeObjectListExact(t *testing.T) {
	s, rows := listFixture(t)
	b, _ := newNativeObjectBudget(27,100)
	l, err := newNativeObjectList(context.Background(), s, rows, b, listFuel(3))
	if err != nil || l.nodes != 16 || l.bytes != 60 || *b != (nativeObjectBudget{11,40}) { t.Fatal(l,b,err) }
	first := rows[0]
	rows[0] = nil
	if o, ok := l.at(0); !ok || o != first { t.Fatal("caller slice alias") }
	if _, ok := l.at(-1); ok { t.Fatal("negative index") }
	if _, ok := l.at(3); ok { t.Fatal("large index") }
	out, err := filterNativeObjectList(context.Background(), l, []string{"a","n"}, int64(1), b, listFuel(5))
	if err != nil || out.nodes != 11 || out.bytes != 40 || *b != (nativeObjectBudget{}) { t.Fatal(out,b,err) }
	for i:=0;i<2;i++ { if o,ok:=out.at(i); !ok || o!=first { t.Fatal(i,o,ok) } }
	if len(l.items)!=3 { t.Fatal("original changed") }
}

func TestNativeObjectListRejections(t *testing.T) {
	s, rows := listFixture(t)
	for _, pair := range [][2]int{{15,60},{16,59}} {
		b,_:=newNativeObjectBudget(pair[0],pair[1]); before:=*b
		if l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));l!=nil||e==nil||*b!=before { t.Fatal(l,b,e) }
	}
	b,_:=newNativeObjectBudget(4096,1<<20); before:=*b
	wrong,_:=newNativeObject(nil)
	for _, input:=range [][]*nativeObject{{rows[0],wrong},{rows[0],nil},make([]*nativeObject,65)} {
		if l,e:=newNativeObjectList(context.Background(),s,input,b,listFuel(100));l!=nil||e==nil||*b!=before { t.Fatal(l,b,e) }
	}
	if l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(2));l!=nil||e==nil||*b!=before { t.Fatal(l,b,e) }
	l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));if e!=nil {t.Fatal(e)};before=*b
	for _, tc:=range []struct{path []string; v any; fuel int}{
		{[]string{"a","n"},true,100},{[]string{"a"},rows[0],100},{[]string{"a","missing"},int64(1),100},{[]string{"a","n"},int64(1),4},
	} {
		if out,e:=filterNativeObjectList(context.Background(),l,tc.path,tc.v,b,listFuel(tc.fuel));out!=nil||e==nil||*b!=before {t.Fatal(tc,out,b,e)}
	}
	ss,_:=newNativeObjectSchema([]nativeObjectSchemaField{{"x","string",nil}})
	large,_:=newNativeObject([]nativeObjectField{{"x",strings.Repeat("a",maxObjectBytes-1)}})
	if out,e:=newNativeObjectList(context.Background(),ss,[]*nativeObject{large,large,large,large,large},b,listFuel(5));out!=nil||e==nil||*b!=before { t.Fatal(out,b,e) }
}

func TestNativeObjectListEmptyAndCancellation(t *testing.T) {
	s, rows:=listFixture(t)
	b,_:=newNativeObjectBudget(1,0)
	l,e:=newNativeObjectList(context.Background(),s,nil,b,listFuel(0));if e!=nil||l.nodes!=1||l.bytes!=0||*b!=(nativeObjectBudget{}) {t.Fatal(l,b,e)}
	for n:=1;n<=5;n++ {
		b,_:=newNativeObjectBudget(16,60);before:=*b
		ctx:=&replacementPollContext{Context:context.Background(),remaining:n}
		if l,e:=newNativeObjectList(ctx,s,rows,b,listFuel(3));l!=nil||!errors.Is(e,context.Canceled)||*b!=before {t.Fatal(n,l,b,e)}
	}
	b,_=newNativeObjectBudget(16,60);l,e=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));if e!=nil {t.Fatal(e)}
	for n:=1;n<=8;n++ {
		b,_:=newNativeObjectBudget(11,40);before:=*b
		ctx:=&replacementPollContext{Context:context.Background(),remaining:n}
		if out,e:=filterNativeObjectList(ctx,l,[]string{"a","n"},int64(1),b,listFuel(5));out!=nil||!errors.Is(e,context.Canceled)||*b!=before {t.Fatal(n,out,b,e)}
	}
}

func TestNativeObjectListConcurrent(t *testing.T) {
	s,rows:=listFixture(t); b,_:=newNativeObjectBudget(16,60)
	l,e:=newNativeObjectList(context.Background(),s,rows,b,listFuel(3));if e!=nil {t.Fatal(e)}
	var wg sync.WaitGroup
	for i:=0;i<32;i++ {wg.Add(1);go func(){defer wg.Done();for j:=0;j<20;j++ {
		b,_:=newNativeObjectBudget(6,20)
		out,e:=filterNativeObjectList(context.Background(),l,[]string{"a","n"},int64(42),b,listFuel(4))
		if e!=nil||out.nodes!=6||out.bytes!=20||*b!=(nativeObjectBudget{}) {t.Error(out,b,e);return}
		if o,ok:=out.at(0);!ok||o!=rows[1] {t.Error(o,ok);return}
	}}()};wg.Wait()
}
