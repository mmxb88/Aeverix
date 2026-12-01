package corebridge

import (
	"context"
	"errors"
	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	"testing"
)

func dp(id, code, typ string, deps []string, bindings ...Binding) DataProgram {
	return DataProgram{Program: task(id, code, deps...), OutputType: typ, Bindings: bindings}
}
func dataPolicy() workflow.Policy {
	return workflow.Policy{Workers: 2, Fuel: 500, OutputBytes: 256, AllowEmit: true}
}
func TestDataflowRealCalculation(t *testing.T) {
	ps := []DataProgram{dp("z", "emit input_a * input_b;", "int", []string{"a", "b"}, Binding{"input_a", "a"}, Binding{"input_b", "b"}), dp("a", "emit 6;", "int", nil), dp("b", "emit 7;", "int", nil)}
	x, e := ExecuteData(context.Background(), ps, dataPolicy())
	if e != nil || x.Values["z"] != (Scalar{"int", "42"}) || x.Results["z"].Steps <= x.Results["a"].Steps {
		t.Fatal(x, e)
	}
}
func TestDataflowExactIntAndBool(t *testing.T) {
	ps := []DataProgram{dp("a", "emit -9223372036854775807 - 1;", "int", nil), dp("b", "emit input_a < 0;", "bool", []string{"a"}, Binding{"input_a", "a"}), dp("c", "emit !input_b;", "bool", []string{"b"}, Binding{"input_b", "b"})}
	x, e := ExecuteData(context.Background(), ps, dataPolicy())
	if e != nil || x.Values["a"].Value != "-9223372036854775808" || x.Values["b"].Value != "true" || x.Values["c"].Value != "false" {
		t.Fatal(x, e)
	}
}
func TestDataflowRejectInvalidBindings(t *testing.T) {
	for _, b := range [][]Binding{{{"input_x; emit 9;", "a"}}, {{"input_x", "missing"}}, {{"input_x", "a"}, {"input_x", "a"}}, {{"x", "a"}}} {
		ps := []DataProgram{dp("a", "emit 6;", "int", nil), dp("b", "emit input_x;", "int", []string{"a"}, b...)}
		if x, e := ExecuteData(context.Background(), ps, dataPolicy()); !errors.Is(e, workflow.ErrInvalid) || x.Values != nil {
			t.Fatal(x, e)
		}
	}
}
func TestDataflowNoTextCoercionOrPartialResults(t *testing.T) {
	for _, src := range []string{`emit "42";`, `emit "0; emit 999;";`, `emit true;`, `emit 1; emit 2;`, `let a = 1;`, `assert false;`} {
		ps := []DataProgram{dp("a", src, "int", nil), dp("b", "emit input_x;", "int", []string{"a"}, Binding{"input_x", "a"})}
		if x, e := ExecuteData(context.Background(), ps, dataPolicy()); e == nil || x.Values != nil || x.Results != nil {
			t.Fatal(src, x, e)
		}
	}
}
func TestDataflowBudgetsAndPermissions(t *testing.T) {
	ps := []DataProgram{dp("a", "emit 6;", "int", nil), dp("b", "emit input_x;", "int", []string{"a"}, Binding{"input_x", "a"})}
	for _, p := range []workflow.Policy{{Workers: 2, Fuel: 199, OutputBytes: 256, AllowEmit: true}, {Workers: 2, Fuel: 500, OutputBytes: 1, AllowEmit: true}, {Workers: 2, Fuel: 500, OutputBytes: 256}} {
		if x, e := ExecuteData(context.Background(), ps, p); e == nil || x.Values != nil {
			t.Fatal(x, e)
		}
	}
	ps[1].Fuel = 1
	if x, e := ExecuteData(context.Background(), ps, dataPolicy()); e == nil || x.Values != nil {
		t.Fatal(x, e)
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if x, e := ExecuteData(ctx, ps, dataPolicy()); !errors.Is(e, context.Canceled) || x.Values != nil {
		t.Fatal(x, e)
	}
}
