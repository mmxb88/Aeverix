package core

import (
	"context"
	"errors"
	"reflect"
	"sync"
	"testing"
)

func TestPreparedSchemaAndPermissions(t *testing.T) {
	schema := map[string]string{"input_x": "int"}
	src := "emit input_x;"
	if p, e := PrepareBound(src, schema, Permissions{}); !errors.Is(e, ErrPermission) || p != nil {
		t.Fatal(p, e)
	}
	p, e := PrepareBound(src, schema, Permissions{AllowEmit: true})
	if e != nil {
		t.Fatal(e)
	}
	schema["input_x"] = "bool"
	cases := []map[string]Value{nil, {"input_x": {Type: "bool", Bool: boundPtr(true)}}, {"input_y": {Type: "int", Int: boundPtr("7")}}, {"input_x": {Type: "int", Int: boundPtr("7")}, "input_y": {Type: "int", Int: boundPtr("8")}}, {"input_x": {Type: "int", Int: boundPtr("07")}}}
	for _, in := range cases {
		r, e := p.RunContext(context.Background(), in, DefaultLimits(100))
		if e == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(in, r, e)
		}
	}
	r, e := p.RunContext(context.Background(), map[string]Value{"input_x": {Type: "int", Int: boundPtr("7")}}, DefaultLimits(100))
	if e != nil || r.Values == nil || *(*r.Values)[0].Int != "7" {
		t.Fatal(r, e)
	}
	for _, invalid := range []*BoundProgram{nil, {}} {
		if r, e := invalid.RunContext(context.Background(), nil, DefaultLimits(100)); e == nil || r.Values != nil {
			t.Fatal(r, e)
		}
	}
}

func TestPreparedLimitsAndCancellation(t *testing.T) {
	p, e := PrepareBound("emit list_sum(input_x);", map[string]string{"input_x": "ints"}, Permissions{AllowEmit: true})
	if e != nil {
		t.Fatal(e)
	}
	in := map[string]Value{"input_x": {Type: "ints", Ints: boundPtr([]string{"6", "7"})}}
	for _, l := range []Limits{{5, 100, 2}, {100, 1, 2}, {100, 100, 1}, {0, 100, 2}} {
		r, e := p.RunContext(context.Background(), in, l)
		if e == nil || r.Values != nil || r.Steps != 0 {
			t.Fatal(l, r, e)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()
	if r, e := p.RunContext(ctx, in, DefaultLimits(100)); !errors.Is(e, context.Canceled) || r.Values != nil {
		t.Fatal(r, e)
	}
	r, e := p.RunContext(context.Background(), in, DefaultLimits(100))
	if e != nil || *(*r.Values)[0].Int != "13" {
		t.Fatal(r, e)
	}
}

func TestPreparedConcurrentParity(t *testing.T) {
	src := "emit input_x * 7; emit text_rune_count(input_s);"
	schema := map[string]string{"input_x": "int", "input_s": "string"}
	policy := Permissions{AllowEmit: true}
	p, e := PrepareBound(src, schema, policy)
	if e != nil {
		t.Fatal(e)
	}
	var wg sync.WaitGroup
	for i := 0; i < 64; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			in := map[string]Value{"input_x": {Type: "int", Int: boundPtr([]string{"6", "0", "-1", "9007199254740993"}[i%4])}, "input_s": {Type: "string", String: boundPtr("é🙂a")}}
			for _, fuel := range []int{1, 5, 100} {
				l := DefaultLimits(fuel)
				a, x := RunBoundContext(context.Background(), src, in, l, policy)
				b, y := p.RunContext(context.Background(), in, l)
				if !reflect.DeepEqual(a, b) || errText(x) != errText(y) {
					t.Error(i, fuel, a, x, b, y)
				}
			}
		}(i)
	}
	wg.Wait()
}
