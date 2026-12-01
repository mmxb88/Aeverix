package workflow

import (
	"errors"
	"fmt"
	"math/rand"
	"reflect"
	"testing"
)

func TestDiamond(t *testing.T) {
	tasks := []Task{{"collect", nil, 2}, {"analyze", []string{"collect"}, 4}, {"check", []string{"collect"}, 3}, {"report", []string{"check", "analyze"}, 1}}
	got, err := Build(tasks, 2, 10)
	want := Plan{[][]string{{"collect"}, {"analyze", "check"}, {"report"}}, 10}
	if err != nil || !reflect.DeepEqual(got, want) {
		t.Fatalf("%+v %v", got, err)
	}
	for i := 0; i < 20; i++ {
		rand.New(rand.NewSource(int64(i))).Shuffle(len(tasks), func(i, j int) { tasks[i], tasks[j] = tasks[j], tasks[i] })
		next, err := Build(tasks, 2, 10)
		if err != nil || !reflect.DeepEqual(next, want) {
			t.Fatalf("unstable plan: %+v %v", next, err)
		}
	}
}

func TestBudget(t *testing.T) {
	tasks := []Task{{"a", nil, 5}, {"b", nil, 5}}
	if p, e := Build(tasks, 2, 9); !errors.Is(e, ErrBudget) || !reflect.DeepEqual(p, Plan{}) {
		t.Fatal(p, e)
	}
	if p, e := Build(tasks, 2, 10); e != nil || p.TotalFuel != 10 {
		t.Fatal(p, e)
	}
}

func TestInvalid(t *testing.T) {
	for _, tasks := range [][]Task{
		nil, {{"a", nil, 0}}, {{"a", nil, MaxTaskFuel + 1}}, {{"../x", nil, 1}}, {{"a", nil, 1}, {"a", nil, 1}}, {{"a", []string{"missing"}, 1}}, {{"a", []string{"a"}, 1}}, {{"a", nil, 1}, {"b", []string{"a", "a"}, 1}},
	} {
		if p, e := Build(tasks, 1, MaxTaskFuel); !errors.Is(e, ErrInvalid) || !reflect.DeepEqual(p, Plan{}) {
			t.Fatal(tasks, p, e)
		}
	}
	for _, workers := range []int{0, MaxWorkers + 1} {
		if _, e := Build([]Task{{"a", nil, 1}}, workers, 1); !errors.Is(e, ErrInvalid) {
			t.Fatal(e)
		}
	}
}

func TestCycleNoPartialPlan(t *testing.T) {
	tasks := []Task{{"a", []string{"b"}, 1}, {"b", []string{"a"}, 1}, {"free", nil, 1}}
	if p, e := Build(tasks, 2, 3); !errors.Is(e, ErrCycle) || !reflect.DeepEqual(p, Plan{}) {
		t.Fatal(p, e)
	}
}

func TestRandomDAGInvariants(t *testing.T) {
	rng := rand.New(rand.NewSource(42))
	for trial := 0; trial < 200; trial++ {
		tasks := make([]Task, MaxTasks)
		for i := range tasks {
			tasks[i] = Task{ID: fmt.Sprintf("t%02d", i), Fuel: 1 + rng.Intn(10)}
			for j := 0; j < i; j++ {
				if len(tasks[i].DependsOn) < MaxDependencies && rng.Intn(5) == 0 {
					tasks[i].DependsOn = append(tasks[i].DependsOn, tasks[j].ID)
				}
			}
		}
		total := 0
		deps := map[string][]string{}
		for _, task := range tasks {
			total += task.Fuel
			deps[task.ID] = task.DependsOn
		}
		rng.Shuffle(len(tasks), func(i, j int) { tasks[i], tasks[j] = tasks[j], tasks[i] })
		workers := 1 + rng.Intn(MaxWorkers)
		p, e := Build(tasks, workers, total)
		if e != nil || p.TotalFuel != total {
			t.Fatal(p, e)
		}
		seen := map[string]bool{}
		for _, wave := range p.Waves {
			if len(wave) == 0 || len(wave) > workers {
				t.Fatal(wave)
			}
			for _, id := range wave {
				if seen[id] {
					t.Fatal(id)
				}
				for _, dep := range deps[id] {
					if !seen[dep] {
						t.Fatal(id, dep)
					}
				}
			}
			for _, id := range wave {
				seen[id] = true
			}
		}
		if len(seen) != len(tasks) {
			t.Fatal(seen)
		}
	}
}

func TestBoundsAndNoMutation(t *testing.T) {
	tasks := make([]Task, MaxTasks+1)
	for i := range tasks {
		tasks[i] = Task{fmt.Sprintf("t%d", i), nil, 1}
	}
	if _, e := Build(tasks, 1, MaxTasks+1); !errors.Is(e, ErrInvalid) {
		t.Fatal(e)
	}
	tasks = tasks[:MaxTasks]
	for i := 0; i < MaxDependencies+1; i++ {
		tasks[MaxTasks-1].DependsOn = append(tasks[MaxTasks-1].DependsOn, tasks[i].ID)
	}
	if _, e := Build(tasks, 1, MaxTasks); !errors.Is(e, ErrInvalid) {
		t.Fatal(e)
	}
	deps := []string{"z", "a"}
	tasks = []Task{{"z", nil, 1}, {"a", nil, 1}, {"b", deps, 1}}
	if _, e := Build(tasks, 2, 3); e != nil || !reflect.DeepEqual(deps, []string{"z", "a"}) {
		t.Fatal(e, deps)
	}
}
