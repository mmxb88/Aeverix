package workflow

import (
	"context"
	"errors"
	"fmt"
	"reflect"
	"strings"
	"testing"
)

type limitBackend struct {
	checks                       int
	widths, allowances, ceilings []int
	fault                        func([]Program) error
	output                       string
}

func (b *limitBackend) Check(Program, Policy) error { b.checks++; return nil }
func (b *limitBackend) RunWave(_ context.Context, ps []Program, p Policy) ([]Outcome, error) {
	b.widths = append(b.widths, len(ps))
	b.allowances = append(b.allowances, p.OutputBytes)
	b.ceilings = append(b.ceilings, p.Workers)
	if b.fault != nil {
		if err := b.fault(ps); err != nil {
			return nil, err
		}
	}
	out := make([]Outcome, len(ps))
	for i := range out {
		out[i] = Outcome{Output: b.output, Steps: ps[i].Fuel}
	}
	return out, nil
}

func limitPrograms() []Program {
	ps := make([]Program, 9)
	for i := range ps {
		ps[i] = Program{Task: Task{ID: fmt.Sprintf("t%d", i), Fuel: 1}, Code: "emit 1;"}
	}
	ps[8].DependsOn = []string{"t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7"}
	return ps
}

func TestWorkerLimitPreservesPlanAndBudgets(t *testing.T) {
	p := Policy{Workers: 4, Fuel: 9, OutputBytes: 40, AllowEmit: true}
	fixed := &limitBackend{output: "x"}
	want, err := Execute(context.Background(), limitPrograms(), p, fixed)
	if err != nil {
		t.Fatal(err)
	}
	b := &limitBackend{output: "x"}
	limits := []int{0, 2, 99}
	calls := 0
	ctx := WithWorkerLimit(context.Background(), func() int {
		if b.checks != 9 {
			t.Fatal("sampling before complete preflight")
		}
		v := limits[calls]
		calls++
		return v
	})
	got, err := Execute(ctx, limitPrograms(), p, b)
	if err != nil || !reflect.DeepEqual(got, want) || calls != 3 {
		t.Fatal(got, err, calls)
	}
	if !reflect.DeepEqual(b.widths, []int{1, 2, 1, 4, 1}) || !reflect.DeepEqual(b.allowances, []int{10, 10, 10, 9, 32}) || !reflect.DeepEqual(b.widths, b.ceilings) {
		t.Fatal(b)
	}
}

func TestWorkerLimitCannotExpandOutput(t *testing.T) {
	p := Policy{Workers: 4, Fuel: 9, OutputBytes: 40, AllowEmit: true}
	b := &limitBackend{output: strings.Repeat("x", 11)}
	got, err := Execute(WithWorkerLimit(context.Background(), func() int { return 1 }), limitPrograms(), p, b)
	if !errors.Is(err, ErrExecution) || got.Results != nil || len(b.widths) != 1 {
		t.Fatal(got, err, b)
	}
}

func TestWorkerLimitCancellationAndFailure(t *testing.T) {
	p := Policy{Workers: 4, Fuel: 9, OutputBytes: 40, AllowEmit: true}
	for _, cancelDuringSample := range []bool{true, false} {
		t.Run(fmt.Sprint(cancelDuringSample), func(t *testing.T) {
			ctx, cancel := context.WithCancel(context.Background())
			defer cancel()
			b := &limitBackend{fault: func([]Program) error { return errors.New("private failure") }}
			ctx = WithWorkerLimit(ctx, func() int {
				if cancelDuringSample {
					cancel()
				}
				return 1
			})
			got, err := Execute(ctx, limitPrograms(), p, b)
			if got.Results != nil {
				t.Fatal(got)
			}
			if cancelDuringSample {
				if !errors.Is(err, context.Canceled) || len(b.widths) != 0 {
					t.Fatal(err, b)
				}
			} else if !errors.Is(err, ErrExecution) || len(b.widths) != 1 {
				t.Fatal(err, b)
			}
		})
	}
}

func TestWorkerLimitOptOutAndSingleWorker(t *testing.T) {
	ctx := WithWorkerLimit(context.Background(), func() int { t.Fatal("unexpected sampling"); return 1 })
	for _, c := range []struct {
		ctx     context.Context
		workers int
	}{{ctx, 1}, {WithWorkerLimit(ctx, nil), 4}} {
		b := &limitBackend{}
		if _, err := Execute(c.ctx, limitPrograms(), Policy{Workers: c.workers, Fuel: 9, OutputBytes: 40, AllowEmit: true}, b); err != nil {
			t.Fatal(err)
		}
	}
}

func TestWorkerLimitExhaustive(t *testing.T) {
	for workers := 1; workers <= MaxWorkers; workers++ {
		for n := -1; n <= MaxWorkers+2; n++ {
			p := Policy{Workers: workers, Fuel: 9, OutputBytes: 40, AllowEmit: true}
			fixed, adaptive := &limitBackend{output: "x"}, &limitBackend{output: "x"}
			want, e := Execute(context.Background(), limitPrograms(), p, fixed)
			got, err := Execute(WithWorkerLimit(context.Background(), func() int { return n }), limitPrograms(), p, adaptive)
			if e != nil || err != nil || !reflect.DeepEqual(want, got) {
				t.Fatal(workers, n, e, err)
			}
			for _, w := range adaptive.widths {
				if w > min(workers, max(1, n)) {
					t.Fatal(workers, n, w)
				}
			}
		}
	}
}

func BenchmarkWorkerLimit(b *testing.B) {
	ps := limitPrograms()
	p := Policy{Workers: 4, Fuel: 9, OutputBytes: 40, AllowEmit: true}
	for _, c := range []struct {
		name string
		ctx  context.Context
	}{{"fixed", context.Background()}, {"full", WithWorkerLimit(context.Background(), func() int { return 4 })}, {"serial", WithWorkerLimit(context.Background(), func() int { return 1 })}} {
		b.Run(c.name, func(b *testing.B) {
			b.ReportAllocs()
			for i := 0; i < b.N; i++ {
				if _, err := Execute(c.ctx, ps, p, &limitBackend{}); err != nil {
					b.Fatal(err)
				}
			}
		})
	}
}
