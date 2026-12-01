package corebridge

import (
	"context"
	"errors"
	"reflect"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
)

func TestTypedFlowReal(t *testing.T) {
	ps := []DataProgram{
		dp("text", `emit "é; emit 999;";`, "string", nil),
		dp("list", `emit ints(6,7,9007199254740993);`, "ints", nil),
		dp("copy", `emit input_text;`, "string", []string{"text"}, Binding{"input_text", "text"}),
		dp("calc", `emit at(input_list,0)*at(input_list,1);`, "int", []string{"list"}, Binding{"input_list", "list"}),
		dp("check", `emit input_calc == 42 && len(input_copy)>0;`, "bool", []string{"copy", "calc"}, Binding{"input_calc", "calc"}, Binding{"input_copy", "copy"}),
	}
	p := dataPolicy()
	p.Fuel = 500
	p.OutputBytes = 1024
	x, e := ExecuteTyped(context.Background(), ps, p)
	if e != nil || len(x.Values) != 5 {
		t.Fatal(x, e)
	}
	if *x.Values["copy"].String != "é; emit 999;" || *x.Values["calc"].Int != "42" || !*x.Values["check"].Bool || !reflect.DeepEqual(*x.Values["list"].Ints, []string{"6", "7", "9007199254740993"}) {
		t.Fatal(x)
	}
	if x.Results["copy"].Steps != 3 {
		t.Fatal(x.Results["copy"])
	}
}
func TestTypedFlowRefusesInvalidAndPartial(t *testing.T) {
	for _, ps := range [][]DataProgram{
		{dp("a", `emit "42";`, "int", nil)},
		{dp("a", `emit "\xff";`, "string", nil)},
		{dp("a", `emit ints(1);`, "ints", nil), dp("b", `emit input_x+1;`, "int", []string{"a"}, Binding{"input_x", "a"})},
		{dp("a", `emit 1;`, "int", nil), dp("b", `emit input_x; assert false;`, "int", []string{"a"}, Binding{"input_x", "a"})},
		{dp("a", `emit 1;`, "int", nil), dp("b", `emit input_x;`, "int", nil, Binding{"input_x", "a"})},
	} {
		x, e := ExecuteTyped(context.Background(), ps, dataPolicy())
		if e == nil || x.Values != nil || x.Results != nil {
			t.Fatal(x, e)
		}
	}
}
func TestTypedFlowLimitsAndCancellation(t *testing.T) {
	ps := []DataProgram{dp("a", `emit ints(6,7);`, "ints", nil), dp("b", `emit at(input_x,0);`, "int", []string{"a"}, Binding{"input_x", "a"})}
	for _, p := range []workflow.Policy{{Workers: 2, Fuel: 199, OutputBytes: 256, AllowEmit: true}, {Workers: 2, Fuel: 500, OutputBytes: 2, AllowEmit: true}, {Workers: 2, Fuel: 500, OutputBytes: 256}} {
		if x, e := ExecuteTyped(context.Background(), ps, p); e == nil || x.Values != nil {
			t.Fatal(x, e)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if x, e := ExecuteTyped(ctx, ps, dataPolicy()); !errors.Is(e, context.Canceled) || x.Values != nil {
		t.Fatal(x, e)
	}
}
