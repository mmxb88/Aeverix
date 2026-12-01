package core

import (
	"context"
	"testing"
)

func TestPreparedProgramSchemaMismatchNoPartial(t *testing.T) {
	p, err := PrepareBound("emit input_x;", map[string]string{"input_x": "int"}, Permissions{AllowEmit: true})
	if err != nil {
		t.Fatal(err)
	}
	n := "7"
	b := true
	for _, inputs := range []map[string]Value{
		nil,
		{"input_y": {Type: "int", Int: &n}},
		{"input_x": {Type: "bool", Bool: &b}},
		{"input_x": {Type: "int", Int: &n}, "input_y": {Type: "int", Int: &n}},
	} {
		r, err := p.RunContext(context.Background(), inputs, DefaultLimits(100))
		if err == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(r, err)
		}
	}
	r, err := p.RunContext(context.Background(), map[string]Value{"input_x": {Type: "int", Int: &n}}, DefaultLimits(100))
	if err != nil || r.Values == nil || len(*r.Values) != 1 || (*r.Values)[0].Int == nil || *(*r.Values)[0].Int != n {
		t.Fatal(r, err)
	}
}
