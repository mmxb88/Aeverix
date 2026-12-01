package core

import (
	"context"
	"fmt"
	"strings"
	"sync"
	"testing"
	"time"
)

func checkSharedCacheStats(t *testing.T,s sharedCacheStats) {
	t.Helper()
	if s.plainEntries+s.boundEntries>MaxCacheEntries || s.plainBytes+s.boundBytes>MaxCacheSourceBytes || s.plainInstructions+s.boundInstructions>MaxCacheInstructions ||
		s.plain.Entries>s.plainEntries || s.bound.Entries>s.boundEntries || s.plain.SourceBytes>s.plainBytes || s.bound.KeyBytes>s.boundBytes || s.plain.Instructions>s.plainInstructions || s.bound.Instructions>s.boundInstructions {
		t.Error("retention exceeded",s)
	}
}

func TestSharedCacheBudgetPartitions(t *testing.T) {
	var a Cache
	var b BoundCache
	grant:=Permissions{AllowEmit:true}
	pa,e:=a.Get("emit 42;")
	if e!=nil{t.Fatal(e)}
	pb,e:=b.Get("emit 7;",nil,grant)
	if e!=nil{t.Fatal(e)}
	p,e:=newSharedCacheBudget(&a,&b,16,8)
	if e!=nil{t.Fatal(e)}
	for total:=0;total<=MaxCacheEntries;total++ {
		for split:=0;split<=total;split++ {
			if e:=p.setCapacity(total,split);e!=nil{t.Fatal(total,split,e)}
			for i:=0;i<MaxCacheEntries+1;i++ {
				src:=fmt.Sprintf("emit %d;",i)
				if _,e:=a.Get(src);e!=nil{t.Fatal(e)}
				if _,e:=b.Get(src,nil,grant);e!=nil{t.Fatal(e)}
			}
			s:=p.stats()
			checkSharedCacheStats(t,s)
			if s.plain.Entries!=split||s.bound.Entries!=total-split||s.plainEntries!=split||s.boundEntries!=total-split {t.Fatal(total,split,s)}
		}
	}
	before:=p.stats()
	for _,v:=range [][2]int{{-1,0},{17,0},{4,-1},{4,5}} {
		if e:=p.setCapacity(v[0],v[1]);e==nil||p.stats()!=before{t.Fatal(v,e,p.stats())}
	}
	if e:=a.setMaxEntries(16);e==nil{t.Fatal("plain bypass")}
	if e:=b.SetMaxEntries(16);e==nil{t.Fatal("bound bypass")}
	if p.stats()!=before{t.Fatal("invalid update changed budget")}
	if e:=p.setCapacity(0,0);e!=nil{t.Fatal(e)}
	if s:=p.stats();s.plain!=(CacheStats{})||s.bound!=(BoundCacheStats{}){t.Fatal(s)}
	r,e:=pa.ExecuteContext(context.Background(),DefaultLimits(100))
	if e!=nil||r.Output!="42\n"{t.Fatal(r,e)}
	v,e:=pb.RunContext(context.Background(),nil,DefaultLimits(100))
	if e!=nil||v.Values==nil||len(*v.Values)!=1||(*v.Values)[0].Int==nil||*(*v.Values)[0].Int!="7"{t.Fatal(v,e)}
}

func TestSharedCacheBudgetLogicalSize(t *testing.T) {
	var a Cache
	var b BoundCache
	p,e:=newSharedCacheBudget(&a,&b,2,1)
	if e!=nil{t.Fatal(e)}
	// One slot gets 8192 source/key bytes and 2048 instructions.
	// Valid but oversized source must compile and bypass retention.
	src:="emit 42;"+strings.Repeat(" ",8192)
	pa,e:=a.Get(src)
	if e!=nil||pa==nil{t.Fatal(pa,e)}
	pb,e:=b.Get(src,nil,Permissions{AllowEmit:true})
	if e!=nil||pb==nil{t.Fatal(pb,e)}
	if s:=p.stats();s.plain!=(CacheStats{})||s.bound!=(BoundCacheStats{}){t.Fatal(s)}
	// Repeat statements with compact source; compiled instruction count is
	// checked directly rather than assuming a fixed bytecode expansion.
	for n:=512;n<=2048;n*=2 {
		src=strings.Repeat("emit 1;",n)
		if len(src)>MaxBytes{t.Fatal("fixture source too large")}
		q,e:=a.Get(src)
		if e!=nil{t.Fatal(e)}
		s:=p.stats()
		checkSharedCacheStats(t,s)
		if (len(src)>s.plainBytes||len(q.main)>s.plainInstructions)&&s.plain.Entries!=0 {t.Fatal("oversized program retained",s)}
		if e:=p.setCapacity(0,0);e!=nil{t.Fatal(e)}
		if e:=p.setCapacity(2,1);e!=nil{t.Fatal(e)}
	}
}

func TestSharedCacheBudgetInflightAndOwners(t *testing.T) {
	var a Cache
	var b,other BoundCache
	p,e:=newSharedCacheBudget(&a,&b,16,8)
	if e!=nil{t.Fatal(e)}
	if dup,e:=newSharedCacheBudget(&a,&other,16,8);dup!=nil||e==nil{t.Fatal(dup,e)}
	var otherPlain Cache
	if dup,e:=newSharedCacheBudget(&otherPlain,&b,16,8);dup!=nil||e==nil{t.Fatal(dup,e)}
	// Rejection must not mark the previously unowned cache.
	if e:=other.SetMaxEntries(1);e!=nil{t.Fatal(e)}
	if e:=otherPlain.setMaxEntries(1);e!=nil{t.Fatal(e)}
	started,release:=make(chan struct{}),make(chan struct{})
	done:=make(chan error,1)
	go func(){
		_,e:=a.get("emit 7;",func(src string)(*Program,error){close(started);<-release;return Compile(src)})
		done<-e
	}()
	var once sync.Once
	unblock:=func(){once.Do(func(){close(release)})}
	defer unblock()
	select{case <-started:case <-time.After(3*time.Second):t.Fatal("compile not started")}
	resized:=make(chan error,1)
	go func(){resized<-p.setCapacity(0,0)}()
	select{case e:=<-resized:if e!=nil{t.Fatal(e)};case <-time.After(3*time.Second):t.Fatal("repartition blocked")}
	unblock()
	select{case e:=<-done:if e!=nil{t.Fatal(e)};case <-time.After(3*time.Second):t.Fatal("compile timeout")}
	if s:=p.stats();s.plain!=(CacheStats{})||s.bound!=(BoundCacheStats{}){t.Fatal(s)}
}

func TestSharedCacheBudgetConcurrent(t *testing.T) {
	var a Cache
	var b BoundCache
	p,e:=newSharedCacheBudget(&a,&b,16,8)
	if e!=nil{t.Fatal(e)}
	var wg sync.WaitGroup
	for i:=0;i<8;i++{
		wg.Add(1)
		go func(i int){
			defer wg.Done()
			for j:=0;j<64;j++{
				switch {
				case i==0:
					total:=j%17
					if e:=p.setCapacity(total,j%(total+1));e!=nil{t.Error(e);return}
				case i%2==0:
					n:=(i+j)%23
					r,e:=a.Run(fmt.Sprintf("emit %d;",n),100)
					if e!=nil||r.Output!=fmt.Sprintf("%d\n",n){t.Error(r,e);return}
				default:
					n:=(i+j)%23
					q,e:=b.Get(fmt.Sprintf("emit %d;",n),nil,Permissions{AllowEmit:true})
					if e!=nil{t.Error(e);return}
					r,e:=q.RunContext(context.Background(),nil,DefaultLimits(100))
					if e!=nil||r.Values==nil||len(*r.Values)!=1||(*r.Values)[0].Int==nil||*(*r.Values)[0].Int!=fmt.Sprint(n){t.Error(r,e);return}
				}
				checkSharedCacheStats(t,p.stats())
			}
		}(i)
	}
	wg.Wait()
	if e:=p.setCapacity(0,0);e!=nil{t.Fatal(e)}
	if s:=p.stats();s.plain!=(CacheStats{})||s.bound!=(BoundCacheStats{}){t.Fatal(s)}
}
