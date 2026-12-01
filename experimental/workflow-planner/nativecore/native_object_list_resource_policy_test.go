package core

import (
	"context"
	"errors"
	"testing"
)

func TestNativeObjectCollectionResourcePolicy(t *testing.T) {
	for _, tc := range []struct {
		s ResourceSample
		workers int
		want bool
	}{
		{ResourceSample{4, 0, false}, 1, false},
		{ResourceSample{0, 1<<40, true}, 1, false},
		{ResourceSample{4, 1<<40, true}, 0, false},
		{ResourceSample{4, 1<<40, true}, MaxSchedulerWorkers+1, false},
		{ResourceSample{1, (96<<20)-1, true}, 1, false},
		{ResourceSample{1, 96<<20, true}, 1, true},
		{ResourceSample{1, 1<<40, true}, 2, false},
		{ResourceSample{2, (128<<20)-1, true}, 2, false},
		{ResourceSample{2, 128<<20, true}, 2, true},
		{ResourceSample{4, (192<<20)-1, true}, 4, false},
		{ResourceSample{4, 192<<20, true}, 4, true},
		{ResourceSample{4, ^uint64(0), true}, 4, true},
	} {
		if got:=collectionIndexAllowed(tc.s,tc.workers);got!=tc.want {t.Fatal(tc,got)}
	}
}

func TestNativeObjectResourceAwareGroupTransitions(t *testing.T) {
	l:=adaptiveGroupRows(t,64,64)
	path:=[]string{"k"}
	calls:=0
	samples:=[]ResourceSample{{4,192<<20,true},{4,0,false},{4,192<<20,true},{1,192<<20,true}}
	sample:=func() ResourceSample {s:=samples[calls];calls++;return s}
	for i,wantFuel:=range []int{340,2208,340,2208} {
		b,_:=newNativeObjectBudget(385,3072)
		used:=0
		o,e:=groupNativeObjectListResourceAware(context.Background(),l,path,nil,4,sample,b,func()error{used++;return nil})
		if e!=nil||used!=wantFuel||calls!=i+1||*b!=(nativeObjectBudget{})||len(o.items)!=64 {t.Fatal(i,used,calls,o,b,e)}
		for j,row:=range o.items {k,_:=row.lookup("key");c,_:=row.lookup("count");if k!=int64(j)||c!=int64(1){t.Fatal(j,k,c)}}
	}
	b,_:=newNativeObjectBudget(385,3072)
	o,e:=groupNativeObjectListResourceAware(context.Background(),l,path,nil,1,nil,b,listFuel(2208))
	if e!=nil||len(o.items)!=64||*b!=(nativeObjectBudget{}){t.Fatal(o,b,e)}
}

func TestNativeObjectResourceAwareGroupSkipsProbe(t *testing.T) {
	calls:=0
	sample:=func()ResourceSample{calls++;return ResourceSample{4,192<<20,true}}
	for _,l:=range []*nativeObjectList{adaptiveGroupRows(t,15,15),indexedGroupFixture(t,"bool",[]any{true,false},[]int64{1,2})}{
		b,_:=newNativeObjectBudget(4096,1<<20)
		o,e:=groupNativeObjectListResourceAware(context.Background(),l,[]string{"k"},nil,1,sample,b,listFuel(3000))
		if e!=nil||o==nil||calls!=0{t.Fatal(o,e,calls)}
	}
	l:=adaptiveGroupRows(t,64,64)
	b,_:=newNativeObjectBudget(385,3072);before:=*b
	for _,tc:=range []struct{key,sum []string;workers int}{
		{nil,nil,1},{[]string{"missing"},nil,1},{[]string{"k"},[]string{"missing"},1},{[]string{"k"},nil,0},
	}{
		if o,e:=groupNativeObjectListResourceAware(context.Background(),l,tc.key,tc.sum,tc.workers,sample,b,listFuel(3000));o!=nil||e==nil||calls!=0||*b!=before{t.Fatal(tc,o,e,calls,b)}
	}
	ctx,cancel:=context.WithCancel(context.Background());cancel()
	if o,e:=groupNativeObjectListResourceAware(ctx,l,[]string{"k"},nil,1,sample,b,listFuel(3000));o!=nil||!errors.Is(e,context.Canceled)||calls!=0||*b!=before{t.Fatal(o,e,calls,b)}
}

func TestNativeObjectResourceAwareGroupAtomic(t *testing.T) {
	l:=adaptiveGroupRows(t,64,64)
	ctx,cancel:=context.WithCancel(context.Background());defer cancel()
	b,_:=newNativeObjectBudget(385,3072);before:=*b
	calls:=0
	sample:=func()ResourceSample{calls++;cancel();return ResourceSample{4,192<<20,true}}
	if o,e:=groupNativeObjectListResourceAware(ctx,l,[]string{"k"},nil,4,sample,b,listFuel(340));o!=nil||!errors.Is(e,context.Canceled)||calls!=1||*b!=before{t.Fatal(o,e,calls,b)}
	for _,tc:=range []struct{s ResourceSample;fuel int}{
		{ResourceSample{4,192<<20,true},339},{ResourceSample{4,0,false},2207},
	}{
		if o,e:=groupNativeObjectListResourceAware(context.Background(),l,[]string{"k"},nil,4,func()ResourceSample{return tc.s},b,listFuel(tc.fuel));o!=nil||e==nil||*b!=before{t.Fatal(tc,o,e,b)}
	}
}
