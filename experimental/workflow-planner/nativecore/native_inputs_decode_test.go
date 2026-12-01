package core

import (
	"context"
	"fmt"
	"reflect"
	"strings"
	"testing"
)

func baselineDecode(ctx context.Context, inputs map[string]Value, limits Limits) (map[string]string, map[string]any, int, error) {
	if err := executionErr(ctx); err != nil {
		return nil, nil, 0, err
	}
	if err := limits.Validate(); err != nil {
		return nil, nil, 0, err
	}
	if len(inputs) > MaxBoundInputs || len(inputs) > limits.Fuel {
		return nil, nil, 0, fmt.Errorf("input fuel or count limit")
	}
	types := make(map[string]string, len(inputs))
	env := make(map[string]any, len(inputs))
	bytes, elements := 0, 0
	for name, input := range inputs {
		if !boundName(name) {
			return nil, nil, 0, fmt.Errorf("invalid input name")
		}
		v, n, count, err := boundValue(input)
		if err != nil {
			return nil, nil, 0, err
		}
		bytes += len(name) + n
		elements += count
		if bytes > MaxBoundInputBytes || elements > limits.ListElements {
			return nil, nil, 0, fmt.Errorf("input byte or list budget")
		}
		types[name], env[name] = input.Type, v
	}
	return types, env, elements, nil
}

// Mirrors the former prepared-program schema validation after decoding.
func baselinePreparedDecode(ctx context.Context, inputs map[string]Value, limits Limits, expected map[string]string) (map[string]any, int, error) {
	types, env, elements, err := baselineDecode(ctx, inputs, limits)
	if err != nil {
		return nil, 0, err
	}
	if len(types) != len(expected) {
		return nil, 0, fmt.Errorf("input schema mismatch")
	}
	for name, typ := range types {
		if expected[name] != typ {
			return nil, 0, fmt.Errorf("input schema mismatch")
		}
	}
	return env, elements, nil
}
func candidatePreparedDecode(ctx context.Context, inputs map[string]Value, limits Limits, expected map[string]string) (map[string]any, int, error) {
	_, env, elements, err := decodeBoundInputsWithSchema(ctx, inputs, limits, expected, true)
	return env, elements, err
}
func decodeFixture(n int) (map[string]Value, map[string]string) {
	inputs := make(map[string]Value, n)
	types := make(map[string]string, n)
	for i := 0; i < n; i++ {
		name := fmt.Sprintf("input_%d", i)
		val := "9007199254740993"
		inputs[name] = Value{Type: "int", Int: &val}
		types[name] = "int"
	}
	return inputs, types
}
func TestPreparedDecodeParity(t *testing.T) {
	ctx := context.Background()
	l := DefaultLimits(100)
	check := func(ctx context.Context, in map[string]Value, lim Limits, expected map[string]string) {
		t.Helper()
		a, n, e := baselinePreparedDecode(ctx, in, lim, expected)
		b, m, f := candidatePreparedDecode(ctx, in, lim, expected)
		if fmt.Sprint(e) != fmt.Sprint(f) || n != m || !reflect.DeepEqual(a, b) {
			t.Fatalf("%v %v %v != %v %v %v", a, n, e, b, m, f)
		}
	}
	for n := 0; n <= 16; n++ {
		in, types := decodeFixture(n)
		check(ctx, in, l, types)
		check(ctx, in, l, nil)
		a, b, n, e := baselineDecode(ctx, in, l)
		c, d, m, f := decodeBoundInputs(ctx, in, l)
		if fmt.Sprint(e) != fmt.Sprint(f) || n != m || !reflect.DeepEqual(a, c) || !reflect.DeepEqual(b, d) {
			t.Fatal("unprepared parity")
		}
	}
	in, types := decodeFixture(1)
	check(ctx, in, l, map[string]string{"input_other": "int"})
	check(ctx, in, l, map[string]string{"input_0": "bool"})
	check(nil, in, l, types)
	canceled, cancel := context.WithCancel(ctx)
	cancel()
	check(canceled, in, l, types)
	check(ctx, in, Limits{}, types)
	bad := "01"
	check(ctx, map[string]Value{"input_0": {Type: "int", Int: &bad}}, l, nil)
	txt := strings.Repeat("x", MaxBoundInputBytes)
	check(ctx, map[string]Value{"input_0": {Type: "string", String: &txt}}, l, nil)
	list := []string{"1", "2"}
	check(ctx, map[string]Value{"input_0": {Type: "ints", Ints: &list}}, Limits{100, 100, 1}, nil)
	flag := true
	str := "abc"
	check(ctx, map[string]Value{"input_a": {Type: "bool", Bool: &flag}, "input_b": {Type: "string", String: &str}, "input_c": {Type: "ints", Ints: &list}}, l, map[string]string{"input_a": "bool", "input_b": "string", "input_c": "ints"})
}
func BenchmarkPreparedDecode(b *testing.B) {
	for _, n := range []int{1, 4, 16} {
		in, types := decodeFixture(n)
		ctx := context.Background()
		l := DefaultLimits(100)
		for _, tc := range []struct {
			name string
			fn   func(context.Context, map[string]Value, Limits, map[string]string) (map[string]any, int, error)
		}{{"before", baselinePreparedDecode}, {"after", candidatePreparedDecode}} {
			b.Run(fmt.Sprintf("%d/%s", n, tc.name), func(b *testing.B) {
				b.ReportAllocs()
				for i := 0; i < b.N; i++ {
					env, _, err := tc.fn(ctx, in, l, types)
					if err != nil || len(env) != n {
						b.Fatal(err)
					}
				}
			})
		}
	}
}
