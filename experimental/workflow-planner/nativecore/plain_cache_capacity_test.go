package core

import (
	"context"
	"fmt"
	"sync"
	"testing"
	"time"
)

func TestPlainCacheCapacityLRU(t *testing.T) {
	var c Cache
	get := func(n int) *Program {
		t.Helper()
		p,e := c.Get(fmt.Sprintf("emit %d;",n))
		if e != nil { t.Fatal(e) }
		return p
	}
	var saved [MaxCacheEntries]*Program
	for i:=range saved { saved[i]=get(i) }
	if c.Stats().Entries != MaxCacheEntries { t.Fatal(c.Stats()) }
	if get(0)!=saved[0] {t.Fatal("warm hit")}
	if e:=c.setMaxEntries(2);e!=nil {t.Fatal(e)}
	if c.Stats().Entries!=2 || get(0)!=saved[0] || get(15)!=saved[15] {t.Fatal("LRU shrink",c.Stats())}
	before:=c.Stats()
	for _,n:=range []int{-1,MaxCacheEntries+1} {
		if e:=c.setMaxEntries(n);e==nil||c.Stats()!=before {t.Fatal(n,e,c.Stats())}
	}
	if e:=c.setMaxEntries(0);e!=nil||c.Stats()!=(CacheStats{})||c.entries!=nil||c.head!=nil||c.tail!=nil {t.Fatal(e,c.Stats())}
	if get(0)==get(0)||c.Stats()!=(CacheStats{}) {t.Fatal("disabled retention")}
	for i,p:=range saved {
		r,e:=p.ExecuteContext(context.Background(),DefaultLimits(100))
		if e!=nil||r.Output!=fmt.Sprintf("%d\n",i) {t.Fatal(i,r,e)}
	}
	if e:=c.setMaxEntries(1);e!=nil{t.Fatal(e)}
	if get(42)!=get(42)||c.Stats().Entries!=1 {t.Fatal(c.Stats())}
}

func TestPlainCacheCapacityInflight(t *testing.T) {
	var c Cache
	warm,e:=c.Get("emit 42;")
	if e!=nil{t.Fatal(e)}
	started,release:=make(chan struct{}),make(chan struct{})
	type outcome struct{p *Program;e error}
	done:=make(chan outcome,1)
	go func(){
		p,e:=c.get("emit 7;",func(s string)(*Program,error){close(started);<-release;return Compile(s)})
		done<-outcome{p,e}
	}()
	var once sync.Once
	unblock:=func(){once.Do(func(){close(release)})}
	defer unblock()
	select{case <-started:case <-time.After(3*time.Second):t.Fatal("compilation not started")}
	// Resizing must not wait on compileMu while compilation is blocked.
	resized:=make(chan error,1)
	go func(){resized<-c.setMaxEntries(0)}()
	select{case e:=<-resized:if e!=nil{t.Fatal(e)};case <-time.After(3*time.Second):t.Fatal("resize blocked by compilation")}
	if c.Stats()!=(CacheStats{}) {t.Fatal(c.Stats())}
	unblock()
	select{
	case o:=<-done:
		if o.e!=nil||o.p==nil{t.Fatal(o.e)}
		r,e:=o.p.ExecuteContext(context.Background(),DefaultLimits(100))
		if e!=nil||r.Output!="7\n"{t.Fatal(r,e)}
	case <-time.After(3*time.Second):t.Fatal("compilation did not complete")
	}
	if c.Stats()!=(CacheStats{}) {t.Fatal("in-flight insertion retained a program")}
	r,e:=warm.ExecuteContext(context.Background(),DefaultLimits(100))
	if e!=nil||r.Output!="42\n"{t.Fatal(r,e)}
}

func TestPlainCacheCapacityConcurrent(t *testing.T) {
	var c Cache
	var wg sync.WaitGroup
	for i:=0;i<8;i++ {
		wg.Add(1)
		go func(i int){
			defer wg.Done()
			for j:=0;j<64;j++{
				if i==0{
					if e:=c.setMaxEntries(j%17);e!=nil{t.Error(e);return}
				}else{
					r,e:=c.Run(fmt.Sprintf("emit %d;",(i+j)%23),100)
					if e!=nil||r.Output!=fmt.Sprintf("%d\n",(i+j)%23){t.Error(r,e);return}
				}
				c.mu.Lock()
				limit:=c.maxEntriesLocked()
				ok:=len(c.entries)<=limit&&c.sourceBytes>=0&&c.sourceBytes<=MaxCacheSourceBytes&&c.instructions>=0&&c.instructions<=MaxCacheInstructions
				count,bytes,ins:=0,0,0
				var prev *cacheEntry
				for node:=c.head;node!=nil&&count<=MaxCacheEntries;node=node.next{
					if node.prev!=prev||c.entries[node.src]!=node{ok=false}
					count++;bytes+=len(node.src);ins+=node.instructions;prev=node
				}
				ok=ok&&count==len(c.entries)&&bytes==c.sourceBytes&&ins==c.instructions&&prev==c.tail
				c.mu.Unlock()
				if !ok{t.Error("cache accounting or links inconsistent");return}
			}
		}(i)
	}
	wg.Wait()
	if e:=c.setMaxEntries(0);e!=nil||c.Stats()!=(CacheStats{}){t.Fatal(e,c.Stats())}
}

func TestPlainCacheCapacityScheduler(t *testing.T) {
	s,e:=NewScheduler(2)
	if e!=nil{t.Fatal(e)}
	defer s.Close()
	jobs:=[]BatchJob{{"emit 1;",100},{"emit 2;",100}}
	check:=func(){
		t.Helper()
		r,e:=s.RunBatch(context.Background(),jobs)
		if e!=nil||len(r)!=2{t.Fatal(r,e)}
		for i,row:=range r{if row.Err!=nil||row.Result.Output!=fmt.Sprintf("%d\n",i+1){t.Fatal(row)}}
	}
	check()
	if s.cache.Stats().Entries!=2{t.Fatal(s.cache.Stats())}
	if e:=s.cache.setMaxEntries(0);e!=nil{t.Fatal(e)}
	check()
	if s.cache.Stats()!=(CacheStats{}){t.Fatal(s.cache.Stats())}
	if e:=s.cache.setMaxEntries(1);e!=nil{t.Fatal(e)}
	check()
	if s.cache.Stats().Entries!=1{t.Fatal(s.cache.Stats())}
}
