package core

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"testing"
	"time"
)

func integratedResourceFixture(t *testing.T)(*sharedResourceController,*Scheduler,*BoundCache){
	t.Helper()
	s,e:=NewScheduler(4)
	if e!=nil{t.Fatal(e)}
	t.Cleanup(s.Close)
	b:=&BoundCache{}
	c,e:=newSharedResourceController(s,b,4,16,8)
	if e!=nil{t.Fatal(e)}
	return c,s,b
}

func checkIntegratedResources(t *testing.T,c *sharedResourceController,id uint64,sample ResourceSample,want coordinatedResourceTargets){
	t.Helper()
	got,e:=c.observe(id,sample)
	if e!=nil||got!=want||c.scheduler.WorkerLimit()!=want.workers{t.Fatal(id,got,e,want,c.scheduler.WorkerLimit())}
	st:=c.budget.stats()
	checkSharedCacheStats(t,st)
	if st.plainEntries!=want.cacheEntries*c.plainWeight/MaxCacheEntries||st.boundEntries!=want.cacheEntries-st.plainEntries{t.Fatal(st,want)}
}

func TestIntegratedResourcesRecoveryAndHandles(t *testing.T){
	c,s,b:=integratedResourceFixture(t)
	high:=ResourceSample{4,256<<20,true}
	low:=ResourceSample{4,16<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	full:=coordinatedResourceTargets{4,16,true}
	for _,id:=range []uint64{1,1,1,2,2}{checkIntegratedResources(t,c,id,high,base)}
	checkIntegratedResources(t,c,3,high,full)
	p,e:=s.cache.Get("emit 42;")
	if e!=nil{t.Fatal(e)}
	q,e:=b.Get("emit 7;",nil,Permissions{AllowEmit:true})
	if e!=nil{t.Fatal(e)}
	for i:=0;i<7;i++{
		src:=fmt.Sprintf("emit %d;",i+100)
		if _,e:=s.cache.Get(src);e!=nil{t.Fatal(e)}
		if _,e:=b.Get(src,nil,Permissions{AllowEmit:true});e!=nil{t.Fatal(e)}
	}
	if st:=c.budget.stats();st.plain.Entries!=8||st.bound.Entries!=8{t.Fatal(st)}
	if e:=s.SetWorkerLimit(1);e==nil{t.Fatal("worker bypass")}
	if e:=s.cache.setMaxEntries(16);e==nil{t.Fatal("plain bypass")}
	if e:=b.SetMaxEntries(16);e==nil{t.Fatal("bound bypass")}
	checkIntegratedResources(t,c,4,ResourceSample{4,192<<20,true},coordinatedResourceTargets{4,4,false})
	checkIntegratedResources(t,c,5,low,base)
	if st:=c.budget.stats();st.plain!=(CacheStats{})||st.bound!=(BoundCacheStats{}){t.Fatal(st)}
	r,e:=p.Execute(100)
	if e!=nil||r.Output!="42\n"{t.Fatal(r,e)}
	v,e:=q.RunContext(context.Background(),nil,DefaultLimits(100))
	if e!=nil||v.Values==nil||len(*v.Values)!=1||(*v.Values)[0].Int==nil||*(*v.Values)[0].Int!="7"{t.Fatal(v,e)}
	for _,id:=range []uint64{6,7}{checkIntegratedResources(t,c,id,high,base)}
	checkIntegratedResources(t,c,8,high,full)
	s.Close()
	if st:=c.budget.stats();st.plainEntries!=0||st.boundEntries!=0||st.plain!=(CacheStats{})||st.bound!=(BoundCacheStats{}){t.Fatal(st)}
	if got,e:=c.observe(9,high);got!=base||!errors.Is(e,ErrSchedulerClosed){t.Fatal(got,e)}
}

func TestIntegratedResourcesDrainAdmission(t *testing.T){
	c,s,_:=integratedResourceFixture(t)
	high:=ResourceSample{4,256<<20,true}
	low:=ResourceSample{4,16<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	for _,id:=range []uint64{1,2}{checkIntegratedResources(t,c,id,high,base)}
	checkIntegratedResources(t,c,3,high,coordinatedResourceTargets{4,16,true})
	// Gate cold compilation rather than cache.mu. Resizing must not
	// acquire compileMu; workers release cache.mu before blocking here.
	s.cache.compileMu.Lock()
	locked:=true
	defer func(){if locked{s.cache.compileMu.Unlock()}}()
	type outcome struct{rows []BatchResult;e error}
	jobs:=make([]BatchJob,16)
	for i:=range jobs{jobs[i]=BatchJob{"emit 42;",100}}
	first,second:=make(chan outcome,1),make(chan outcome,1)
	go func(){r,e:=s.RunBatch(context.Background(),jobs);first<-outcome{r,e}}()
	awaitState(t,func()bool{return s.Stats().Active==4})
	checkIntegratedResources(t,c,4,low,base)
	if st:=s.Stats();st.Active!=4||st.Queued!=12||st.Dispatched!=4{t.Fatal(st)}
	ctx,cancel:=context.WithCancel(context.Background())
	defer cancel()
	go func(){r,e:=s.RunBatch(ctx,jobs);second<-outcome{r,e}}()
	awaitState(t,func()bool{return s.Stats().Outstanding==32})
	if st:=s.Stats();st.Active!=4||st.Queued!=28||st.Dispatched!=4{t.Fatal(st)}
	if r,e:=s.RunBatch(context.Background(),jobs[:1]);r!=nil||!errors.Is(e,ErrSchedulerBusy){t.Fatal(r,e)}
	cancel()
	s.cache.compileMu.Unlock()
	locked=false
	wait:=func(ch <-chan outcome)outcome{
		t.Helper()
		select{case r:=<-ch:return r;case <-time.After(5*time.Second):t.Fatal("drain timeout");return outcome{}}
	}
	a,z:=wait(first),wait(second)
	if a.e!=nil||z.e!=nil||len(a.rows)!=16||len(z.rows)!=16{t.Fatal(a,z)}
	for i,r:=range a.rows{if r.Err!=nil||r.Result.Output!="42\n"||r.Sequence!=uint64(i+1)||r.Dispatch!=r.Sequence{t.Fatal(i,r)}}
	for i,r:=range z.rows{if !errors.Is(r.Err,context.Canceled)||r.Result!=(Result{})||r.Sequence!=uint64(i+17)||r.Dispatch!=r.Sequence{t.Fatal(i,r)}}
	if st:=s.Stats();st!=(SchedulerStats{Dispatched:32}){t.Fatal(st)}
	if st:=c.budget.stats();st.plain!=(CacheStats{})||st.bound!=(BoundCacheStats{}){t.Fatal(st)}
}

func TestIntegratedResourcesCloseInflight(t *testing.T){
	c,s,b:=integratedResourceFixture(t)
	high:=ResourceSample{4,256<<20,true}
	for _,id:=range []uint64{1,2}{checkIntegratedResources(t,c,id,high,coordinatedResourceTargets{1,0,false})}
	checkIntegratedResources(t,c,3,high,coordinatedResourceTargets{4,16,true})
	if _,e:=b.Get("emit 7;",nil,Permissions{AllowEmit:true});e!=nil{t.Fatal(e)}
	s.cache.compileMu.Lock()
	locked:=true
	defer func(){if locked{s.cache.compileMu.Unlock()}}()
	done:=make(chan error,1)
	go func(){r,e:=s.RunBatch(context.Background(),[]BatchJob{{"emit 42;",100}});if e==nil&&(len(r)!=1||r[0].Err!=nil||r[0].Result.Output!="42\n"){e=fmt.Errorf("unexpected drain result")};done<-e}()
	awaitState(t,func()bool{return s.Stats().Active==1})
	closed:=make(chan struct{})
	go func(){s.Close();close(closed)}()
	awaitState(t,func()bool{s.mu.Lock();defer s.mu.Unlock();return s.closed})
	if st:=c.budget.stats();st.plainEntries!=0||st.boundEntries!=0||st.bound!=(BoundCacheStats{}){t.Fatal(st)}
	if r,e:=s.RunBatch(context.Background(),[]BatchJob{{"emit 1;",100}});r!=nil||!errors.Is(e,ErrSchedulerClosed){t.Fatal(r,e)}
	if got,e:=c.observe(4,high);got!=(coordinatedResourceTargets{workers:1})||!errors.Is(e,ErrSchedulerClosed){t.Fatal(got,e)}
	s.cache.compileMu.Unlock()
	locked=false
	select{case e:=<-done:if e!=nil{t.Fatal(e)};case <-time.After(5*time.Second):t.Fatal("drain timeout")}
	select{case <-closed:case <-time.After(5*time.Second):t.Fatal("close timeout")}
	if st:=c.budget.stats();st.plain!=(CacheStats{})||st.bound!=(BoundCacheStats{}){t.Fatal(st)}
}

func TestIntegratedResourcesOwnersAndSplits(t *testing.T){
	for weight:=0;weight<=16;weight++{
		s,e:=NewScheduler(4)
		if e!=nil{t.Fatal(e)}
		b:=&BoundCache{}
		c,e:=newSharedResourceController(s,b,4,16,weight)
		if e!=nil{s.Close();t.Fatal(e)}
		for _,id:=range []uint64{1,2}{checkIntegratedResources(t,c,id,ResourceSample{4,256<<20,true},coordinatedResourceTargets{1,0,false})}
		checkIntegratedResources(t,c,3,ResourceSample{4,256<<20,true},coordinatedResourceTargets{4,16,true})
		checkIntegratedResources(t,c,4,ResourceSample{4,192<<20,true},coordinatedResourceTargets{4,4,false})
		if dup,e:=newSharedResourceController(s,&BoundCache{},4,16,8);dup!=nil||e==nil{t.Fatal(dup,e)}
		other,e:=NewScheduler(4)
		if e!=nil{t.Fatal(e)}
		if dup,e:=newSharedResourceController(other,b,4,16,8);dup!=nil||e==nil||other.WorkerLimit()!=4{t.Fatal(dup,e)}
		if e:=other.SetWorkerLimit(2);e!=nil{t.Fatal(e)}
		other.Close()
		s.Close()
	}
}

func TestIntegratedResourcesConcurrent(t *testing.T){
	c,s,b:=integratedResourceFixture(t)
	var wg sync.WaitGroup
	for i:=0;i<8;i++{
		wg.Add(1)
		go func(i int){
			defer wg.Done()
			for j:=0;j<64;j++{
				src:=fmt.Sprintf("emit %d;",(i+j)%23)
				switch{
				case i==0:
					head:=uint64(256<<20)
					if j%8>=4{head=16<<20}
					if _,e:=c.observe(uint64(j+1),ResourceSample{4,head,true});e!=nil{t.Error(e);return}
				case i%2==0:
					r,e:=s.RunBatch(context.Background(),[]BatchJob{{src,100}})
					if e!=nil||len(r)!=1||r[0].Err!=nil||r[0].Result.Output!=fmt.Sprintf("%d\n",(i+j)%23){t.Error(r,e);return}
				default:
					p,e:=b.Get(src,nil,Permissions{AllowEmit:true})
					if e!=nil{t.Error(e);return}
					r,e:=p.RunContext(context.Background(),nil,DefaultLimits(100))
					if e!=nil||r.Values==nil||len(*r.Values)!=1||(*r.Values)[0].Int==nil||*(*r.Values)[0].Int!=fmt.Sprint((i+j)%23){t.Error(r,e);return}
				}
				checkSharedCacheStats(t,c.budget.stats())
			}
		}(i)
	}
	wg.Wait()
	s.Close()
	if st:=c.budget.stats();st.plain!=(CacheStats{})||st.bound!=(BoundCacheStats{}){t.Fatal(st)}
}
