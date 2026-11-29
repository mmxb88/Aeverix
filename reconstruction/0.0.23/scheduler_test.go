package core

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"testing"
	"time"
)

func TestSchedulerFIFO(t *testing.T) {
	for _, n := range []int{1, 2, 4} {
		t.Run(fmt.Sprint(n), func(t *testing.T) {
			s, _ := NewScheduler(n)
			defer s.Close()
			var wg sync.WaitGroup
			seen := make(map[uint64]bool)
			var mu sync.Mutex
			for a := 0; a < 4; a++ {
				wg.Add(1)
				go func(a int) {
					defer wg.Done()
					for b := 0; b < 8; b++ {
						jobs := make([]BatchJob, 4)
						for i := range jobs {
							jobs[i] = BatchJob{fmt.Sprintf("emit %d;", a*100+b*4+i), 100}
						}
						rs, e := s.RunBatch(context.Background(), jobs)
						if e != nil {
							t.Error(e)
							return
						}
						for i, r := range rs {
							if r.Err != nil || r.Result.Output != fmt.Sprintf("%d\n", a*100+b*4+i) || r.Sequence != r.Dispatch || i > 0 && r.Sequence != rs[i-1].Sequence+1 {
								t.Error(r)
							}
							mu.Lock()
							if seen[r.Sequence] {
								t.Error("duplicate")
							}
							seen[r.Sequence] = true
							mu.Unlock()
						}
					}
				}(a)
			}
			wg.Wait()
			if len(seen) != 128 || s.Stats() != (SchedulerStats{Dispatched: 128}) {
				t.Fatal(len(seen), s.Stats())
			}
			for i := uint64(1); i <= 128; i++ {
				if !seen[i] {
					t.Fatal("gap", i)
				}
			}
		})
	}
}
func TestBatchParity(t *testing.T) {
	s, _ := NewScheduler(4)
	defer s.Close()
	for b := 1; b <= 128; b++ {
		jobs := []BatchJob{{"emit 6*7;", b}, {"emit 1/0;", b}, {"fn f(n:int)->int { if n==0 { return 1; } return n*f(n-1); } emit f(6);", b}, {"emit \"\\xff\";", b}}
		rs, e := s.RunBatch(context.Background(), jobs)
		if e != nil {
			t.Fatal(e)
		}
		for i, j := range jobs {
			want, err := RunBytecode(j.Code, j.Budget)
			got := rs[i]
			if got.Result != want || fmt.Sprint(got.Err) != fmt.Sprint(err) {
				t.Fatal(b, i, got, want, err)
			}
		}
	}
}
func TestSchedulerLimits(t *testing.T) {
	s, _ := NewScheduler(1)
	defer s.Close()
	ctx := context.Background()
	for _, jobs := range [][]BatchJob{nil, make([]BatchJob, 17), {{"emit 1;", 0}}, {{"emit 1;", 10001}}, {{string(make([]byte, MaxBytes+1)), 100}}} {
		if _, e := s.RunBatch(ctx, jobs); e == nil {
			t.Fatal("accepted invalid batch")
		}
	}
	large := make([]BatchJob, 5)
	for i := range large {
		large[i] = BatchJob{string(make([]byte, MaxBytes)), 100}
	}
	if _, e := s.RunBatch(ctx, large); e == nil {
		t.Fatal("batch cap")
	}
	if s.Stats() != (SchedulerStats{}) {
		t.Fatal("partial admission")
	}
	c, cancel := context.WithCancel(ctx)
	cancel()
	if _, e := s.RunBatch(c, []BatchJob{{"emit 1;", 100}}); !errors.Is(e, context.Canceled) {
		t.Fatal(e)
	}
	s.Close()
	if _, e := s.RunBatch(ctx, []BatchJob{{"emit 1;", 100}}); !errors.Is(e, ErrSchedulerClosed) {
		t.Fatal(e)
	}
	if _, e := NewScheduler(0); e == nil {
		t.Fatal("workers")
	}
	if _, e := NewScheduler(5); e == nil {
		t.Fatal("workers")
	}
}
func TestWorkerProfile(t *testing.T) {
	for _, v := range [][3]int{{1, 32, 1}, {8, 64, 2}, {8, 128, 4}, {2, 128, 2}, {0, 128, 0}, {4, 31, 0}} {
		n, e := WorkerProfile(v[0], v[1])
		if n != v[2] || (e != nil) != (v[2] == 0) {
			t.Fatal(v, n, e)
		}
	}
}

func TestSchedulerSaturation(t *testing.T) {
	s, _ := NewScheduler(1)
	defer s.Close()
	s.cache.mu.Lock()
	locked := true
	defer func() {
		if locked {
			s.cache.mu.Unlock()
		}
	}()
	jobs := make([]BatchJob, 16)
	for i := range jobs {
		jobs[i] = BatchJob{"emit 1;", 100}
	}
	type outcome struct {
		r []BatchResult
		e error
	}
	a, b := make(chan outcome, 1), make(chan outcome, 1)
	go func() { r, e := s.RunBatch(context.Background(), jobs); a <- outcome{r, e} }()
	wait := func(n int) {
		t.Helper()
		deadline := time.Now().Add(3 * time.Second)
		for s.Stats().Outstanding != n || s.Stats().Active != 1 {
			if time.Now().After(deadline) {
				t.Fatal("admission timeout", s.Stats())
			}
			time.Sleep(time.Millisecond)
		}
	}
	wait(16)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go func() { r, e := s.RunBatch(ctx, jobs); b <- outcome{r, e} }()
	wait(32)
	if _, e := s.RunBatch(context.Background(), jobs[:1]); !errors.Is(e, ErrSchedulerBusy) {
		t.Fatal(e)
	}
	if st := s.Stats(); st.Outstanding != 32 || st.Active != 1 || st.Queued != 31 {
		t.Fatal(st)
	}
	cancel()
	s.cache.mu.Unlock()
	locked = false
	x, y := <-a, <-b
	if x.e != nil || y.e != nil {
		t.Fatal(x.e, y.e)
	}
	for i, r := range x.r {
		if r.Err != nil || r.Sequence != uint64(i+1) {
			t.Fatal(r)
		}
	}
	for i, r := range y.r {
		if !errors.Is(r.Err, context.Canceled) || r.Sequence != uint64(i+17) || r.Dispatch != r.Sequence {
			t.Fatal(r)
		}
	}
	if s.Stats() != (SchedulerStats{Dispatched: 32}) {
		t.Fatal(s.Stats())
	}
}

func BenchmarkBatch16(b *testing.B) {
	jobs := make([]BatchJob, 16)
	for i := range jobs {
		jobs[i] = BatchJob{"fn f(n:int)->int { if n==0 { return 1; } return n*f(n-1); } emit f(12);", 1000}
	}
	for _, n := range []int{1, 2, 4} {
		b.Run(fmt.Sprintf("workers%d", n), func(b *testing.B) {
			s, _ := NewScheduler(n)
			defer s.Close()
			if _, e := s.RunBatch(context.Background(), jobs); e != nil {
				b.Fatal(e)
			}
			b.ReportAllocs()
			b.ResetTimer()
			for i := 0; i < b.N; i++ {
				r, e := s.RunBatch(context.Background(), jobs)
				if e != nil || r[0].Err != nil {
					b.Fatal(e, r[0].Err)
				}
			}
		})
	}
}
