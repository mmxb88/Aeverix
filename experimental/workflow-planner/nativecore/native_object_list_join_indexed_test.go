package core

import (
	"context"
	"errors"
	"math/rand"
	"sync"
	"testing"
)

func TestNativeObjectIndexedJoinParity(t *testing.T) {
	// Different sized, empty, duplicate and disjoint inputs. Compare exact
	// row identities, schema, logical sizes, and debits against the reference.
	rng := rand.New(rand.NewSource(712))
	for _, typ := range []string{"int", "bool", "string"} {
		for trial := 0; trial < 150; trial++ {
			av := make([]any, rng.Intn(17))
			zv := make([]any, rng.Intn(17))
			fill := func(v []any) {
				for i := range v {
					n := rng.Intn(7)
					switch typ {
					case "int":
						v[i] = int64(n)
					case "bool":
						v[i] = n%2 == 0
					case "string":
						v[i] = []string{"", "a", "é", "z", "a\x00", "界", "aa"}[n]
					}
				}
			}
			fill(av)
			fill(zv)
			a := joinScalarFixture(t, typ, av)
			z := joinScalarFixture(t, typ, zv)
			b1, _ := newNativeObjectBudget(4096, 1<<20)
			b2, _ := newNativeObjectBudget(4096, 1<<20)
			path := []string{"k"}
			want, e := joinNativeObjectLists(context.Background(), a, z, path, path, b1, listFuel(10000))
			got, f := joinNativeObjectListsIndexed(context.Background(), a, z, path, path, b2, listFuel(10000))
			if (e == nil) != (f == nil) || (e != nil && e.Error() != f.Error()) || *b1 != *b2 {
				t.Fatal(typ, trial, e, f, b1, b2)
			}
			if e != nil {
				if want != nil || got != nil || *b1 != (nativeObjectBudget{4096, 1<<20}) {
					t.Fatal("partial failed join")
				}
				continue
			}
			if want.schema.canonical != got.schema.canonical || want.nodes != got.nodes || want.bytes != got.bytes || len(want.items) != len(got.items) {
				t.Fatal("result metadata mismatch", typ, trial)
			}
			for i, row := range want.items {
				for _, field := range []string{"left", "right"} {
					x, xok := row.lookup(field)
					y, yok := got.items[i].lookup(field)
					if !xok || !yok || x != y {
						t.Fatal("result order or identity mismatch", typ, trial, i, field)
					}
				}
			}
		}
	}
}

func TestNativeObjectIndexedJoinFuelAndLimits(t *testing.T) {
	ctx := context.Background()
	path := []string{"k"}
	aVals, zVals := make([]any, 64), make([]any, 64)
	for i := range aVals {
		aVals[i], zVals[i] = int64(i), int64(i+64)
	}
	a, z := joinScalarFixture(t, "int", aVals), joinScalarFixture(t, "int", zVals)
	for _, tc := range []struct{
		right *nativeObjectList
		n, nodes, bytes, fuel int
	}{
		{z, 0, 1, 0, 256},
		{a, 64, 641, 3456, 448},
	} {
		b, _ := newNativeObjectBudget(tc.nodes, tc.bytes)
		got, e := joinNativeObjectListsIndexed(ctx, a, tc.right, path, path, b, listFuel(tc.fuel))
		if e != nil || len(got.items) != tc.n || *b != (nativeObjectBudget{}) {
			t.Fatal(tc.n, got, b, e)
		}
		b, _ = newNativeObjectBudget(tc.nodes, tc.bytes)
		before := *b
		if got, e := joinNativeObjectListsIndexed(ctx, a, tc.right, path, path, b, listFuel(tc.fuel-1)); got != nil || e == nil || *b != before {
			t.Fatal("fuel rejection", tc.n, got, b, e)
		}
	}
	same := make([]any, 9)
	for i := range same { same[i] = int64(1) }
	a, z = joinScalarFixture(t, "int", same), joinScalarFixture(t, "int", same[:8])
	b, _ := newNativeObjectBudget(4096, 1<<20)
	before := *b
	if got,e := joinNativeObjectListsIndexed(ctx,a,z,path,path,b,listFuel(1000)); got != nil || e == nil || e.Error() != "join result item limit" || *b != before {
		t.Fatal(got,b,e)
	}
}

func TestNativeObjectIndexedJoinAtomicAndCancellation(t *testing.T) {
	l := projectFixture(t)
	path := []string{"a","n"}
	ctx := context.Background()
	for _, lim := range [][3]int{{110,490,27},{111,489,27},{111,490,26}} {
		b,_ := newNativeObjectBudget(lim[0],lim[1])
		before := *b
		if got,e:=joinNativeObjectListsIndexed(ctx,l,l,path,path,b,listFuel(lim[2])); got!=nil || e==nil || *b!=before {
			t.Fatal(lim,got,b,e)
		}
	}
	// 1 entry + 27 charged operations + 2 constructor boundaries + final.
	for n:=1;n<=31;n++ {
		b,_:=newNativeObjectBudget(111,490)
		before:=*b
		ctx:=&replacementPollContext{Context:context.Background(),remaining:n}
		if got,e:=joinNativeObjectListsIndexed(ctx,l,l,path,path,b,listFuel(27));got!=nil||!errors.Is(e,context.Canceled)||*b!=before {
			t.Fatal(n,got,b,e)
		}
	}
}

func TestNativeObjectIndexedJoinConcurrent(t *testing.T) {
	l:=projectFixture(t)
	path:=[]string{"a","n"}
	var wg sync.WaitGroup
	for i:=0;i<32;i++ {
		wg.Add(1)
		go func(){
			defer wg.Done()
			for j:=0;j<20;j++ {
				b,_:=newNativeObjectBudget(111,490)
				got,e:=joinNativeObjectListsIndexed(context.Background(),l,l,path,path,b,listFuel(27))
				if e!=nil||len(got.items)!=5||*b!=(nativeObjectBudget{}) {
					t.Error(got,b,e)
					return
				}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkNativeObjectIndexedJoin64(b *testing.B) {
	vals:=make([]any,64)
	for i:=range vals { vals[i]=int64(i) }
	l:=joinScalarFixture(b,"int",vals)
	path:=[]string{"k"}
	for _, tc:=range []struct{
		name string
		run func(context.Context,*nativeObjectList,*nativeObjectList,[]string,[]string,*nativeObjectBudget,func()error)(*nativeObjectList,error)
	}{
		{"reference",joinNativeObjectLists},
		{"indexed",joinNativeObjectListsIndexed},
	} {
		b.Run(tc.name,func(b *testing.B){
			b.ReportAllocs()
			for i:=0;i<b.N;i++ {
				budget,_:=newNativeObjectBudget(641,3456)
				out,e:=tc.run(context.Background(),l,l,path,path,budget,listFuel(10000))
				if e!=nil||len(out.items)!=64||*budget!=(nativeObjectBudget{}) { b.Fatal(out,budget,e) }
			}
		})
	}
}
