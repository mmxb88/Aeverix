package core

import (
	"context"
	"errors"
	"math/rand"
	"sync"
	"testing"
)

func binarySortFixture(t testing.TB, typ string, keys []any) *nativeObjectList {
	t.Helper()
	s, e := newNativeObjectSchema([]nativeObjectSchemaField{{"k",typ,nil},{"id","int",nil}})
	if e != nil { t.Fatal(e) }
	var rows []*nativeObject
	for i,k := range keys {
		o,e := newNativeObject([]nativeObjectField{{"k",k},{"id",int64(i)}})
		if e != nil { t.Fatal(e) }
		rows = append(rows,o)
	}
	b,_ := newNativeObjectBudget(4096,1<<20)
	l,e := newNativeObjectList(context.Background(),s,rows,b,listFuel(len(rows)))
	if e != nil { t.Fatal(e) }
	return l
}

func TestNativeObjectBinarySortParity(t *testing.T) {
	rng := rand.New(rand.NewSource(2801))
	for _,typ := range []string{"int","string"} {
		for trial:=0;trial<200;trial++ {
			keys:=make([]any,rng.Intn(65))
			for i:=range keys {
				n:=rng.Intn(9)
				if typ=="int" {keys[i]=int64(n-4)} else {keys[i]=[]string{"","a","aa","a\x00","é","界","z","b","0"}[n]}
			}
			l:=binarySortFixture(t,typ,keys)
			for _,desc:=range []bool{false,true} {
				b1,_:=newNativeObjectBudget(l.nodes,l.bytes)
				b2,_:=newNativeObjectBudget(l.nodes,l.bytes)
				a,e:=sortNativeObjectList(context.Background(),l,[]string{"k"},desc,b1,listFuel(3000))
				z,f:=sortNativeObjectListBinary(context.Background(),l,[]string{"k"},desc,b2,listFuel(506))
				if e!=nil||f!=nil||*b1!=(nativeObjectBudget{})||*b2!=*b1||a.schema.canonical!=z.schema.canonical||a.nodes!=z.nodes||a.bytes!=z.bytes||len(a.items)!=len(z.items) {t.Fatal(typ,trial,desc,e,f)}
				for i,row:=range a.items {if row!=z.items[i]{t.Fatal("order or identity mismatch",typ,trial,desc,i)}}
				for i,row:=range l.items {id,_:=row.lookup("id");if id!=int64(i){t.Fatal("input mutated")}}
			}
		}
	}
}

func TestNativeObjectBinarySortFuel(t *testing.T) {
	for _,tc:=range []struct{mode string; fuel int}{{"reverse",506},{"sorted",191},{"equal",191}} {
		keys:=make([]any,64)
		for i:=range keys {
			switch tc.mode {case "reverse":keys[i]=int64(64-i);case "sorted":keys[i]=int64(i);default:keys[i]=int64(1)}
		}
		l:=binarySortFixture(t,"int",keys)
		b,_:=newNativeObjectBudget(l.nodes,l.bytes)
		used:=0
		o,e:=sortNativeObjectListBinary(context.Background(),l,[]string{"k"},false,b,func()error{used++;return nil})
		if e!=nil||used!=tc.fuel||*b!=(nativeObjectBudget{}) {t.Fatal(tc,used,o,b,e)}
		for i,row:=range o.items {want:=i;if tc.mode=="reverse"{want=63-i};if row!=l.items[want]{t.Fatal(tc,i)}}
		b,_=newNativeObjectBudget(l.nodes,l.bytes);before:=*b
		if o,e:=sortNativeObjectListBinary(context.Background(),l,[]string{"k"},false,b,listFuel(tc.fuel-1));o!=nil||e==nil||*b!=before{t.Fatal(tc,o,b,e)}
	}
}

func TestNativeObjectBinarySortAtomicCancellation(t *testing.T) {
	keys:=make([]any,64)
	for i:=range keys {keys[i]=int64(64-i)}
	l:=binarySortFixture(t,"int",keys)
	for _,lim:=range [][2]int{{l.nodes-1,l.bytes},{l.nodes,l.bytes-1}}{
		b,_:=newNativeObjectBudget(lim[0],lim[1]);before:=*b
		if o,e:=sortNativeObjectListBinary(context.Background(),l,[]string{"k"},false,b,listFuel(506));o!=nil||e==nil||*b!=before{t.Fatal(lim,o,b,e)}
	}
	for n:=1;n<=509;n++ {
		b,_:=newNativeObjectBudget(l.nodes,l.bytes);before:=*b
		ctx:=&replacementPollContext{Context:context.Background(),remaining:n}
		if o,e:=sortNativeObjectListBinary(ctx,l,[]string{"k"},false,b,listFuel(506));o!=nil||!errors.Is(e,context.Canceled)||*b!=before{t.Fatal(n,o,b,e)}
	}
	for _,path:=range [][]string{nil,{"missing"},{"k.x"}} {
		b,_:=newNativeObjectBudget(l.nodes,l.bytes);before:=*b
		if o,e:=sortNativeObjectListBinary(context.Background(),l,path,false,b,listFuel(506));o!=nil||e==nil||*b!=before{t.Fatal(path,o,b,e)}
	}
	l=binarySortFixture(t,"bool",[]any{true,false})
	b,_:=newNativeObjectBudget(l.nodes,l.bytes);before:=*b
	if o,e:=sortNativeObjectListBinary(context.Background(),l,[]string{"k"},false,b,listFuel(506));o!=nil||e==nil||*b!=before{t.Fatal(o,b,e)}
}

func TestNativeObjectBinarySortConcurrent(t *testing.T) {
	l:=binarySortFixture(t,"int",[]any{int64(2),int64(1),int64(2),int64(1)})
	var wg sync.WaitGroup
	for i:=0;i<32;i++ {
		wg.Add(1)
		go func(){
			defer wg.Done()
			for j:=0;j<20;j++ {
				b,_:=newNativeObjectBudget(l.nodes,l.bytes)
				o,e:=sortNativeObjectListBinary(context.Background(),l,[]string{"k"},false,b,listFuel(13))
				if e!=nil||*b!=(nativeObjectBudget{}){t.Error(o,b,e);return}
				for i,k:=range []int{1,3,0,2}{if o.items[i]!=l.items[k]{t.Error("unstable order");return}}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkNativeObjectBinarySort64(b *testing.B) {
	for _,mode:=range []string{"sorted","reverse","random","duplicates"} {
		keys:=make([]any,64)
		rng:=rand.New(rand.NewSource(2801))
		for i:=range keys {
			switch mode {case "sorted":keys[i]=int64(i);case "reverse":keys[i]=int64(64-i);case "random":keys[i]=int64(rng.Intn(1000));default:keys[i]=int64(i%4)}
		}
		l:=binarySortFixture(b,"int",keys)
		for _,tc:=range []struct{
			name string
			run func(context.Context,*nativeObjectList,[]string,bool,*nativeObjectBudget,func()error)(*nativeObjectList,error)
		}{{"reference",sortNativeObjectList},{"binary",sortNativeObjectListBinary}} {
			b.Run(mode+"/"+tc.name,func(b *testing.B){
				b.ReportAllocs()
				for i:=0;i<b.N;i++ {
					budget,_:=newNativeObjectBudget(l.nodes,l.bytes)
					o,e:=tc.run(context.Background(),l,[]string{"k"},false,budget,listFuel(3000))
					if e!=nil||len(o.items)!=64||*budget!=(nativeObjectBudget{}){b.Fatal(o,budget,e)}
				}
			})
		}
	}
}
