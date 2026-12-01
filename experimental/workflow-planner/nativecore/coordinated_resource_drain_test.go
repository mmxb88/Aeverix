package core

import (
	"context"
	"errors"
	"sync"
	"testing"
	"time"
)

func TestCoordinatedResourceControllerDrainAdmission(t *testing.T) {
	c,s,cache:=coordinatedControllerFixture(t)
	high:=ResourceSample{4,256<<20,true}
	low:=ResourceSample{4,16<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	full:=coordinatedResourceTargets{4,16,true}
	for _,id:=range []uint64{1,2}{checkCoordinatedController(t,c,s,cache,id,high,base)}
	checkCoordinatedController(t,c,s,cache,3,high,full)
	// Hold only the plain scheduler cache lock. Its four dispatched jobs
	// cannot complete, but the dedicated bound cache remains independent.
	s.cache.mu.Lock()
	locked:=true
	defer func(){if locked{s.cache.mu.Unlock()}}()
	type outcome struct{ rows []BatchResult; err error }
	jobs:=make([]BatchJob,16)
	for i:=range jobs{jobs[i]=BatchJob{"emit 42;",100}}
	first,second:=make(chan outcome,1),make(chan outcome,1)
	go func(){r,e:=s.RunBatch(context.Background(),jobs);first<-outcome{r,e}}()
	awaitState(t,func()bool{return s.Stats().Active==4})
	checkCoordinatedController(t,c,s,cache,4,low,base)
	if st:=s.Stats();st.Active!=4||st.Queued!=12||st.Dispatched!=4||st.Outstanding!=16{t.Fatal(st)}
	ctx,cancel:=context.WithCancel(context.Background())
	defer cancel()
	go func(){r,e:=s.RunBatch(ctx,jobs);second<-outcome{r,e}}()
	awaitState(t,func()bool{return s.Stats().Outstanding==32})
	if st:=s.Stats();st.Active!=4||st.Queued!=28||st.Dispatched!=4{t.Fatal(st)}
	// A full queue rejects additional work atomically while existing jobs
	// remain admitted, and fresh low samples do not increase dispatch.
	if r,e:=s.RunBatch(context.Background(),jobs[:1]);r!=nil||!errors.Is(e,ErrSchedulerBusy){t.Fatal(r,e)}
	checkCoordinatedController(t,c,s,cache,5,low,base)
	cancel()
	if st:=s.Stats();st.Active!=4||st.Dispatched!=4||st.Outstanding!=32{t.Fatal(st)}
	s.cache.mu.Unlock()
	locked=false
	wait:=func(ch <-chan outcome) outcome{
		t.Helper()
		select{case r:=<-ch:return r;case <-time.After(5*time.Second):t.Fatal("drain timeout");return outcome{}}
	}
	a,z:=wait(first),wait(second)
	if a.err!=nil||z.err!=nil||len(a.rows)!=16||len(z.rows)!=16{t.Fatal(a,z)}
	for i,r:=range a.rows{
		if r.Err!=nil||r.Result.Output!="42\n"||r.Sequence!=uint64(i+1)||r.Dispatch!=r.Sequence{t.Fatal(i,r)}
	}
	for i,r:=range z.rows{
		if !errors.Is(r.Err,context.Canceled)||r.Result!=(Result{})||r.Sequence!=uint64(i+17)||r.Dispatch!=r.Sequence{t.Fatal(i,r)}
	}
	if st:=s.Stats();st!=(SchedulerStats{Dispatched:32}){t.Fatal(st)}
	if s.WorkerLimit()!=1{t.Fatal(s.WorkerLimit())}
	checkCoordinatedController(t,c,s,cache,6,high,base)
	checkCoordinatedController(t,c,s,cache,7,high,base)
	checkCoordinatedController(t,c,s,cache,8,high,full)
}

func TestCoordinatedResourceControllerSingleOwner(t *testing.T) {
	s,e:=NewScheduler(4)
	if e!=nil{t.Fatal(e)}
	defer s.Close()
	type attempt struct{c *coordinatedResourceController;err error}
	results:=make(chan attempt,2)
	var wg sync.WaitGroup
	for i:=0;i<2;i++{
		wg.Add(1)
		go func(){defer wg.Done();c,e:=newCoordinatedResourceController(s,&BoundCache{},4,16);results<-attempt{c,e}}()
	}
	wg.Wait()
	close(results)
	success,rejected:=0,0
	for r:=range results{
		if r.err==nil&&r.c!=nil{success++}else if r.err!=nil&&r.c==nil{rejected++}else{t.Fatal(r)}
	}
	if success!=1||rejected!=1||s.WorkerLimit()!=1{t.Fatal(success,rejected,s.WorkerLimit())}
}

func TestCoordinatedResourceControllerReusedConcurrent(t *testing.T) {
	c,s,cache:=coordinatedControllerFixture(t)
	high:=ResourceSample{4,256<<20,true}
	base:=coordinatedResourceTargets{1,0,false}
	var wg sync.WaitGroup
	for i:=0;i<32;i++{
		wg.Add(1)
		go func(){defer wg.Done();for j:=0;j<20;j++{
			got,e:=c.observe(1,high)
			if e!=nil||got!=base{t.Error(got,e);return}
		}}()
	}
	wg.Wait()
	checkCoordinatedController(t,c,s,cache,2,high,base)
	checkCoordinatedController(t,c,s,cache,3,high,coordinatedResourceTargets{4,16,true})
}
