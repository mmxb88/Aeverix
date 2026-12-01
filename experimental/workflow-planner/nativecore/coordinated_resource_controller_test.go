package core

import (
	"testing"
)

func coordinatedControllerFixture(t *testing.T) (*coordinatedResourceController,*Scheduler,*BoundCache) {
	t.Helper()
	s,e:=NewScheduler(4)
	if e!=nil{t.Fatal(e)}
	t.Cleanup(s.Close)
	cache:=&BoundCache{}
	c,e:=newCoordinatedResourceController(s,cache,4,16)
	if e!=nil{t.Fatal(e)}
	return c,s,cache
}

func checkCoordinatedController(t *testing.T,c *coordinatedResourceController,s *Scheduler,cache *BoundCache,id uint64,sample ResourceSample,want coordinatedResourceTargets) {
	t.Helper()
	got,e:=c.observe(id,sample)
	cache.mu.Lock()
	limit:=cache.maxEntriesLocked()
	cache.mu.Unlock()
	if e!=nil||got!=want||s.WorkerLimit()!=want.workers||limit!=want.cacheEntries {
		t.Fatal(id,got,e,want,s.WorkerLimit(),limit)
	}
}

func TestCoordinatedResourceControllerRecovery(t *testing.T) {
	c,s,cache:=coordinatedControllerFixture(t)
	high:=ResourceSample{4,256<<20,true}
	low:=ResourceSample{4,16<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	full:=coordinatedResourceTargets{4,16,true}
	for _,id:=range []uint64{1,1,1,2,2} {checkCoordinatedController(t,c,s,cache,id,high,base)}
	checkCoordinatedController(t,c,s,cache,3,high,full)
	p,e:=cache.Get("emit 42;",nil,Permissions{AllowEmit:true})
	if e!=nil||cache.Stats().Entries!=1{t.Fatal(p,e,cache.Stats())}
	// A reused low observation still shrinks immediately, but cannot grow.
	checkCoordinatedController(t,c,s,cache,3,low,base)
	if cache.Stats().Entries!=0{t.Fatal(cache.Stats())}
	checkCoordinatedController(t,c,s,cache,4,high,base)
	checkCoordinatedController(t,c,s,cache,5,high,base)
	checkCoordinatedController(t,c,s,cache,6,high,full)
	if cache.Stats().Entries!=0{t.Fatal("evicted entry unexpectedly resurrected")}
}

func TestCoordinatedResourceControllerChangingTargets(t *testing.T) {
	c,s,cache:=coordinatedControllerFixture(t)
	high:=ResourceSample{4,256<<20,true}
	mid:=ResourceSample{4,192<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	reduced:=coordinatedResourceTargets{4,4,false}
	checkCoordinatedController(t,c,s,cache,1,high,base)
	checkCoordinatedController(t,c,s,cache,2,high,base)
	checkCoordinatedController(t,c,s,cache,3,mid,base)
	checkCoordinatedController(t,c,s,cache,4,mid,base)
	checkCoordinatedController(t,c,s,cache,5,mid,reduced)
	checkCoordinatedController(t,c,s,cache,6,high,reduced)
	checkCoordinatedController(t,c,s,cache,7,high,reduced)
	checkCoordinatedController(t,c,s,cache,8,high,coordinatedResourceTargets{4,16,true})
	checkCoordinatedController(t,c,s,cache,9,mid,reduced)
	checkCoordinatedController(t,c,s,cache,10,ResourceSample{4,0,false},base)
}

func TestCoordinatedResourceControllerRejectAndClose(t *testing.T) {
	c,s,cache:=coordinatedControllerFixture(t)
	high:=ResourceSample{4,256<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	checkCoordinatedController(t,c,s,cache,4,high,base)
	for _,id:=range []uint64{0,3}{
		if got,e:=c.observe(id,high);e==nil||got!=base{t.Fatal(id,got,e)}
	}
	checkCoordinatedController(t,c,s,cache,5,high,base)
	checkCoordinatedController(t,c,s,cache,6,high,coordinatedResourceTargets{4,16,true})
	s.Close()
	if got,e:=c.observe(7,high);e==nil||got.cacheEntries!=0||got.allowScratch{t.Fatal(got,e)}
	cache.mu.Lock()
	limit:=cache.maxEntriesLocked()
	cache.mu.Unlock()
	if limit!=0{t.Fatal(limit)}
	if got,e:=c.observe(8,high);e==nil||got.cacheEntries!=0||got.allowScratch{t.Fatal(got,e)}
}

func TestCoordinatedResourceControllerConfiguration(t *testing.T) {
	s,e:=NewScheduler(2)
	if e!=nil{t.Fatal(e)}
	defer s.Close()
	cache:=&BoundCache{}
	for _,tc:=range []struct{s *Scheduler;c *BoundCache;w,n int}{
		{nil,cache,1,0},{s,nil,1,0},{s,cache,0,0},{s,cache,3,0},{s,cache,2,-1},{s,cache,2,17},
	}{
		if got,e:=newCoordinatedResourceController(tc.s,tc.c,tc.w,tc.n);got!=nil||e==nil{t.Fatal(tc,got,e)}
	}
	if s.WorkerLimit()!=2{t.Fatal("rejected configuration changed scheduler")}
}
