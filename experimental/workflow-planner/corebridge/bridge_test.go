package corebridge

import (
	"context"
	"errors"
	"strings"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
)

func task(id, code string, deps ...string) workflow.Program {
	return workflow.Program{Task: workflow.Task{ID: id, DependsOn: deps, Fuel: 100}, Code: code}
}

func TestCoreWorkflow(t *testing.T) {
	p := workflow.Policy{Workers: 2, Fuel: 300, OutputBytes: 128, AllowEmit: true}
	ps := []workflow.Program{task("final", "emit 6 * 7;", "left", "right"), task("right", "emit 2;"), task("left", "emit 1;")}
	got, err := workflow.Execute(context.Background(), ps, p, Backend{})
	if err != nil || len(got.Results) != 3 || strings.TrimSpace(got.Results["final"].Output) != "42" {
		t.Fatal(got, err)
	}
}

func TestCoreDeniedAndRuntimeFailure(t *testing.T) {
	p := workflow.Policy{Workers: 2, Fuel: 200, OutputBytes: 128}
	ps := []workflow.Program{task("a", "emit 1;"), task("b", "emit 2;", "a")}
	if got, err := workflow.Execute(context.Background(), ps, p, Backend{}); !errors.Is(err, workflow.ErrPreflight) || got.Results != nil {
		t.Fatal(got, err)
	}
	p.AllowEmit = true
	ps[0] = task("a", "assert false;")
	if got, err := workflow.Execute(context.Background(), ps, p, Backend{}); !errors.Is(err, workflow.ErrExecution) || got.Results != nil {
		t.Fatal(got, err)
	}
}
