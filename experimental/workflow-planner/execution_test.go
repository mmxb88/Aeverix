package workflow

import (
	"context"
	"errors"
	"reflect"
	"strings"
	"testing"
)

type fakeBackend struct {
	checks []string
	waves  [][]string
	check  func(Program, Policy) error
	run    func(context.Context, []Program, Policy) ([]Outcome, error)
}

func (f *fakeBackend) Check(p Program, policy Policy) error {
	f.checks = append(f.checks, p.ID)
	if f.check != nil {
		return f.check(p, policy)
	}
	return nil
}
func (f *fakeBackend) RunWave(ctx context.Context, ps []Program, policy Policy) ([]Outcome, error) {
	ids := make([]string, len(ps))
	for i, p := range ps {
		ids[i] = p.ID
	}
	f.waves = append(f.waves, ids)
	if f.run != nil {
		return f.run(ctx, ps, policy)
	}
	return make([]Outcome, len(ps)), nil
}
func programs() []Program {
	return []Program{{Task{"z", []string{"a", "b"}, 2}, "emit 3;"}, {Task{"b", nil, 3}, "emit 2;"}, {Task{"a", nil, 5}, "emit 1;"}}
}
func policy() Policy { return Policy{Workers: 2, Fuel: 10, OutputBytes: 10, AllowEmit: true} }

func TestExecutionPreflightAndWaves(t *testing.T) {
	f := &fakeBackend{}
	f.run = func(_ context.Context, ps []Program, p Policy) ([]Outcome, error) {
		if len(f.checks) != 3 {
			t.Fatal("dispatch before complete preflight")
		}
		want := 5
		if len(ps) == 1 {
			want = 8
		}
		if p.OutputBytes != want || !p.AllowEmit {
			t.Fatal(p)
		}
		out := make([]Outcome, len(ps))
		for i := range ps {
			out[i] = Outcome{Output: ps[i].ID, Steps: ps[i].Fuel}
		}
		return out, nil
	}
	got, err := Execute(context.Background(), programs(), policy(), f)
	if err != nil || got.Plan.TotalFuel != 10 || len(got.Results) != 3 || !reflect.DeepEqual(f.waves, [][]string{{"a", "b"}, {"z"}}) || got.Results["z"].Output != "z" {
		t.Fatal(got, err, f.waves)
	}
}

func TestExecutionRejectsPreflightBeforeDispatch(t *testing.T) {
	f := &fakeBackend{check: func(p Program, _ Policy) error {
		if p.ID == "z" {
			return errors.New("private source")
		}
		return nil
	}}
	got, err := Execute(context.Background(), programs(), policy(), f)
	if !errors.Is(err, ErrPreflight) || strings.Contains(err.Error(), "private source") || len(f.waves) != 0 || got.Results != nil {
		t.Fatal(got, err, f.waves)
	}
}

func TestExecutionRejectsGraphBudgetAndCoreLimit(t *testing.T) {
	f := &fakeBackend{}
	p := policy()
	p.Fuel = 9
	if _, e := Execute(context.Background(), programs(), p, f); !errors.Is(e, ErrBudget) {
		t.Fatal(e)
	}
	ps := programs()
	ps[0].Fuel = CoreMaxFuel + 1
	if _, e := Execute(context.Background(), ps, policy(), f); !errors.Is(e, ErrInvalid) {
		t.Fatal(e)
	}
	ps = programs()
	ps[0].DependsOn = []string{"missing"}
	if _, e := Execute(context.Background(), ps, policy(), f); !errors.Is(e, ErrInvalid) {
		t.Fatal(e)
	}
	if len(f.checks)+len(f.waves) != 0 {
		t.Fatal(f)
	}
}

func TestExecutionFailsClosedOnBackendFaults(t *testing.T) {
	for _, out := range [][]Outcome{nil, {{Err: errors.New("fault")}, {}}, {{Steps: 6}, {}}, {{Output: "123456"}, {}}, {{Steps: -1}, {}}} {
		f := &fakeBackend{run: func(context.Context, []Program, Policy) ([]Outcome, error) { return out, nil }}
		got, err := Execute(context.Background(), programs(), policy(), f)
		if !errors.Is(err, ErrExecution) || len(f.waves) != 1 || got.Results != nil {
			t.Fatal(got, err, f.waves)
		}
	}
}

func TestExecutionNoEmitAndCancellation(t *testing.T) {
	p := policy()
	p.AllowEmit = false
	f := &fakeBackend{run: func(context.Context, []Program, Policy) ([]Outcome, error) { return []Outcome{{Output: "x"}, {}}, nil }}
	if _, e := Execute(context.Background(), programs(), p, f); !errors.Is(e, ErrExecution) || len(f.waves) != 1 {
		t.Fatal(e, f.waves)
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	f = &fakeBackend{run: func(context.Context, []Program, Policy) ([]Outcome, error) { cancel(); return []Outcome{{}, {}}, nil }}
	if got, e := Execute(ctx, programs(), policy(), f); !errors.Is(e, context.Canceled) || got.Results != nil || len(f.waves) != 1 {
		t.Fatal(got, e, f.waves)
	}
}

func TestExecutionAggregateSourceAndOutput(t *testing.T) {
	ps := make([]Program, 5)
	for i := range ps {
		ps[i] = Program{Task{string(rune('a' + i)), nil, 1}, strings.Repeat("x", MaxProgramBytes)}
	}
	f := &fakeBackend{}
	if _, e := Execute(context.Background(), ps, policy(), f); !errors.Is(e, ErrInvalid) || len(f.checks) != 0 {
		t.Fatal(e, f.checks)
	}
	p := policy()
	p.OutputBytes = 1
	f.run = func(_ context.Context, ps []Program, wp Policy) ([]Outcome, error) {
		if len(ps) == 2 && wp.OutputBytes != 0 {
			t.Fatal(wp)
		}
		if len(ps) == 1 {
			return []Outcome{{Output: "a"}}, nil
		}
		return make([]Outcome, len(ps)), nil
	}
	if got, e := Execute(context.Background(), programs(), p, f); e != nil || got.Results["z"].Output != "a" {
		t.Fatal(got, e)
	}
}
