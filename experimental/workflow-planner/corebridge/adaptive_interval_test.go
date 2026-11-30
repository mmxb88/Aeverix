package corebridge

import (
	"context"
	"fmt"
	"reflect"
	"sync"
	"testing"
	"time"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func TestDispatchIntervalExpiry(t *testing.T) {
	now := time.Unix(100, 0)
	calls := 0
	limit := intervalWorkerLimit(func() core.ResourceSample {
		calls++
		if calls == 1 || calls == 3 {
			return core.ResourceSample{CPUs: 4, Headroom: 1 << 30, MemoryKnown: true}
		}
		return core.ResourceSample{}
	}, 10*time.Millisecond, func() time.Time { return now })
	for i, tc := range []struct {
		advance        time.Duration
		workers, calls int
	}{{0, 4, 1}, {9 * time.Millisecond, 4, 1}, {time.Millisecond, 1, 2}, {9 * time.Millisecond, 1, 2}, {time.Millisecond, 4, 3}, {-time.Millisecond, 1, 4}} {
		now = now.Add(tc.advance)
		if got := limit(); got != tc.workers || calls != tc.calls {
			t.Fatal(i, got, calls)
		}
	}
}

func TestDispatchIntervalSlowSampler(t *testing.T) {
	now := time.Unix(100, 0)
	calls := 0
	limit := intervalWorkerLimit(func() core.ResourceSample {
		calls++
		now = now.Add(11 * time.Millisecond)
		return core.ResourceSample{}
	}, 10*time.Millisecond, func() time.Time { return now })
	if limit() != 1 || limit() != 1 || calls != 2 {
		t.Fatal(calls)
	}
}

func TestDispatchIntervalConcurrent(t *testing.T) {
	calls := 0
	limit := intervalWorkerLimit(func() core.ResourceSample {
		calls++
		return core.ResourceSample{CPUs: 4, Headroom: 1 << 30, MemoryKnown: true}
	}, 10*time.Millisecond, func() time.Time { return time.Unix(100, 0) })
	var wg sync.WaitGroup
	for i := 0; i < 64; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if limit() != 4 {
				t.Error("incorrect recommendation")
			}
		}()
	}
	wg.Wait()
	if calls != 1 {
		t.Fatal(calls)
	}
}

func TestDispatchIntervalValidation(t *testing.T) {
	ctx := context.Background()
	for _, interval := range []time.Duration{-1, MaxDispatchSampleInterval + 1} {
		if got, err := WithAdaptiveDispatchInterval(ctx, nil, interval); got != nil || err == nil {
			t.Fatal(got, err)
		}
	}
	if got, err := WithAdaptiveDispatchInterval(nil, nil, 0); got != nil || err == nil {
		t.Fatal(got, err)
	}
	if got, err := WithAdaptiveDispatchInterval(ctx, nil, MaxDispatchSampleInterval); got != ctx || err != nil {
		t.Fatal(got, err)
	}
}

func intervalFixture() ([]workflow.Program, workflow.Policy) {
	ps := make([]workflow.Program, 32)
	for i := range ps {
		ps[i] = workflow.Program{Task: workflow.Task{ID: fmt.Sprintf("t%02d", i), Fuel: 100}, Code: "emit 6 * 7;"}
	}
	return ps, workflow.Policy{Workers: 4, Fuel: 3200, OutputBytes: 256, AllowEmit: true}
}

func TestDispatchIntervalRealWorkflow(t *testing.T) {
	ps, p := intervalFixture()
	fixed, err := workflow.Execute(context.Background(), ps, p, Backend{})
	if err != nil {
		t.Fatal(err)
	}
	for _, interval := range []time.Duration{0, 10 * time.Millisecond} {
		calls := 0
		sample := func() core.ResourceSample {
			calls++
			return core.ResourceSample{CPUs: 4, Headroom: 1 << 30, MemoryKnown: true}
		}
		ctx, err := WithAdaptiveDispatchInterval(context.Background(), sample, interval)
		if err != nil {
			t.Fatal(err)
		}
		got, err := workflow.Execute(ctx, ps, p, Backend{})
		if err != nil || !reflect.DeepEqual(got, fixed) || calls < 1 || calls > 8 || interval == 0 && calls != 8 {
			t.Fatal(err, calls)
		}
		// A new request context must sample independently.
		before := calls
		ctx, err = WithAdaptiveDispatchInterval(context.Background(), sample, interval)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := workflow.Execute(ctx, ps, p, Backend{}); err != nil || calls <= before {
			t.Fatal(err, calls, before)
		}
	}
}

func BenchmarkDispatchInterval(b *testing.B) {
	ps, p := intervalFixture()
	for _, tc := range []struct {
		name     string
		interval time.Duration
		live     bool
	}{{"fixed", 0, false}, {"fresh", 0, true}, {"cached10ms", 10 * time.Millisecond, true}} {
		b.Run(tc.name, func(b *testing.B) {
			calls := 0
			var sample func() core.ResourceSample
			if tc.live {
				sample = func() core.ResourceSample { calls++; return core.SystemResources() }
			}
			b.ReportAllocs()
			b.ResetTimer()
			for i := 0; i < b.N; i++ {
				ctx, err := WithAdaptiveDispatchInterval(context.Background(), sample, tc.interval)
				if err != nil {
					b.Fatal(err)
				}
				if got, err := workflow.Execute(ctx, ps, p, Backend{}); err != nil || len(got.Results) != 32 {
					b.Fatal(err)
				}
			}
			b.ReportMetric(float64(calls)/float64(b.N), "samples/op")
		})
	}
}
