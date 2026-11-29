package core

import (
	"context"
	"errors"
	"sync/atomic"
	"testing"
	"time"
)

// Cancel deterministically on the Nth poll, not on a machine-dependent sleep.
type pollingContext struct {
	context.Context
	cancel context.CancelFunc
	left   atomic.Int64
}

func newPollingContext(n int64) *pollingContext {
	ctx, cancel := context.WithCancel(context.Background())
	p := &pollingContext{Context: ctx, cancel: cancel}
	p.left.Store(n)
	return p
}
func (p *pollingContext) Err() error {
	if p.left.Add(-1) <= 0 {
		p.cancel()
	}
	return p.Context.Err()
}

func TestCancellation(t *testing.T) {
	src := `emit 7; repeat 9000 {} emit 8;`
	limits := DefaultLimits(MaxSteps)
	p, e := Compile(src)
	if e != nil {
		t.Fatal(e)
	}
	var cache Cache
	runs := map[string]func(context.Context) (Result, error){
		"reference": func(ctx context.Context) (Result, error) { return RunContext(ctx, src, limits) },
		"compile":   func(ctx context.Context) (Result, error) { return RunBytecodeContext(ctx, src, limits) },
		"compiled":  func(ctx context.Context) (Result, error) { return p.ExecuteContext(ctx, limits) },
		"cached":    func(ctx context.Context) (Result, error) { return cache.RunContext(ctx, src, limits) },
	}
	for name, run := range runs {
		t.Run(name, func(t *testing.T) {
			for _, n := range []int64{1, 2, 20, 100, 500, 1000} {
				ctx := newPollingContext(n)
				r, e := run(ctx)
				ctx.cancel()
				if !errors.Is(e, context.Canceled) || r != (Result{}) {
					t.Fatal(n, r, e)
				}
			}
			ctx, cancel := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
			defer cancel()
			r, e := run(ctx)
			if !errors.Is(e, context.DeadlineExceeded) || r != (Result{}) {
				t.Fatal(r, e)
			}
			r, e = run(nil)
			if e == nil || r != (Result{}) {
				t.Fatal(r, e)
			}
			r, e = run(context.Background())
			if e != nil || r.Output != "7\n8\n" {
				t.Fatal(r, e)
			}
		})
	}
}
func TestRunningBatchCancellation(t *testing.T) {
	s, e := NewScheduler(1)
	if e != nil {
		t.Fatal(e)
	}
	defer s.Close()
	ctx := newPollingContext(80)
	defer ctx.cancel()
	jobs := []BatchJob{{`emit 7; repeat 9000 {} emit 8;`, MaxSteps}, {`emit 42;`, MaxSteps}}
	r, e := s.RunBatch(ctx, jobs)
	if e != nil || len(r) != 2 {
		t.Fatal(r, e)
	}
	for i, x := range r {
		if !errors.Is(x.Err, context.Canceled) || x.Result != (Result{}) || x.Sequence != uint64(i+1) || x.Dispatch != x.Sequence {
			t.Fatal(x)
		}
	}
	if st := s.Stats(); st != (SchedulerStats{Dispatched: 2}) {
		t.Fatal(st)
	}
	r, e = s.RunBatch(context.Background(), []BatchJob{{`emit 42;`, 100}})
	if e != nil || r[0].Err != nil || r[0].Result.Output != "42\n" {
		t.Fatal(r, e)
	}
}
