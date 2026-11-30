package corebridge

import (
	"context"
	"errors"
	"fmt"
	"reflect"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

type observedDispatch struct {
	Backend
	widths []int
}

func (b *observedDispatch) RunWave(ctx context.Context, ps []workflow.Program, p workflow.Policy) ([]workflow.Outcome, error) {
	b.widths = append(b.widths, len(ps))
	return b.Backend.RunWave(ctx, ps, p)
}

func dispatchFixture() ([]workflow.Program, workflow.Policy) {
	ps := make([]workflow.Program, 8)
	for i := range ps {
		ps[i] = workflow.Program{Task: workflow.Task{ID: fmt.Sprintf("t%d", i), Fuel: 100}, Code: "emit 6 * 7;"}
	}
	return ps, workflow.Policy{Workers: 4, Fuel: 800, OutputBytes: 128, AllowEmit: true}
}

func TestAdaptiveDispatchRealBackend(t *testing.T) {
	ps, p := dispatchFixture()
	fixed, err := workflow.Execute(context.Background(), ps, p, Backend{})
	if err != nil {
		t.Fatal(err)
	}
	b := &observedDispatch{}
	calls := 0
	ctx := WithAdaptiveDispatch(context.Background(), func() core.ResourceSample {
		calls++
		switch calls {
		case 1:
			return core.ResourceSample{}
		case 2:
			return core.ResourceSample{CPUs: 4, MemoryKnown: true, Headroom: 96 << 20}
		default:
			return core.ResourceSample{CPUs: 4, MemoryKnown: true, Headroom: 1 << 30}
		}
	})
	got, err := workflow.Execute(ctx, ps, p, b)
	if err != nil || !reflect.DeepEqual(got, fixed) || calls != 3 || !reflect.DeepEqual(b.widths, []int{1, 2, 1, 4}) {
		t.Fatal(got, err, calls, b.widths)
	}
	for _, out := range got.Results {
		if out.Output != "42\n" {
			t.Fatal(out)
		}
	}
}

func TestAdaptiveDispatchFailClosed(t *testing.T) {
	ps, p := dispatchFixture()
	calls := 0
	ctx := WithAdaptiveDispatch(context.Background(), func() core.ResourceSample {
		calls++
		return core.ResourceSample{}
	})
	p.AllowEmit = false
	if got, err := workflow.Execute(ctx, ps, p, Backend{}); !errors.Is(err, workflow.ErrPreflight) || got.Results != nil || calls != 0 {
		t.Fatal(got, err, calls)
	}
	p.AllowEmit = true
	p.OutputBytes = 8
	if got, err := workflow.Execute(ctx, ps, p, Backend{}); !errors.Is(err, workflow.ErrExecution) || got.Results != nil {
		t.Fatal(got, err)
	}
}

func TestAdaptiveDispatchLiveSampler(t *testing.T) {
	ps, p := dispatchFixture()
	fixed, err := workflow.Execute(context.Background(), ps, p, Backend{})
	if err != nil {
		t.Fatal(err)
	}
	b := &observedDispatch{}
	calls := 0
	ctx := WithAdaptiveDispatch(context.Background(), func() core.ResourceSample {
		calls++
		return core.SystemResources()
	})
	got, err := workflow.Execute(ctx, ps, p, b)
	if err != nil || !reflect.DeepEqual(got, fixed) || calls == 0 {
		t.Fatal(got, err, calls)
	}
	t.Logf("samples=%d widths=%v visible=%+v", calls, b.widths, core.SystemResources())
}

func BenchmarkAdaptiveDispatchRealBackend(b *testing.B) {
	ps, p := dispatchFixture()
	for _, tc := range []struct {
		name   string
		sample func() core.ResourceSample
	}{
		{"fixed", nil},
		{"live", core.SystemResources},
		{"pressure", func() core.ResourceSample { return core.ResourceSample{} }},
	} {
		b.Run(tc.name, func(b *testing.B) {
			b.ReportAllocs()
			for i := 0; i < b.N; i++ {
				if _, err := workflow.Execute(WithAdaptiveDispatch(context.Background(), tc.sample), ps, p, Backend{}); err != nil {
					b.Fatal(err)
				}
			}
		})
	}
}
