package core

import (
	"context"
	"fmt"
	"strconv"
	"strings"
	"unicode/utf8"
)

// Experimental host bindings. The public 0.0.29 module remains unchanged.
const MaxBoundInputs = 16
const MaxBoundInputBytes = 64 << 10

func boundName(name string) bool {
	if !strings.HasPrefix(name, "input_") || len(name) <= 6 || len(name) > 64 {
		return false
	}
	for _, c := range name[6:] {
		if !(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c >= '0' && c <= '9' || c == '_') {
			return false
		}
	}
	return true
}

// CheckBound statically checks a main-program input schema. Functions retain
// local scope; input values must be passed as ordinary typed arguments.
func CheckBound(src string, types map[string]string, policy Permissions) (Analysis, error) {
	if len(types) > MaxBoundInputs {
		return Analysis{}, fmt.Errorf("input count limit")
	}
	for name, typ := range types {
		if !boundName(name) || (typ != "int" && typ != "bool" && typ != "string" && typ != "ints") {
			return Analysis{}, fmt.Errorf("invalid input schema")
		}
	}
	a, err := checkModeInputs(src, false, types)
	if err != nil {
		return Analysis{}, err
	}
	if !policy.AllowEmit && len(a.RequiredPermissions) != 0 {
		return Analysis{}, ErrPermission
	}
	return a, nil
}

func boundInt(s string) (int64, bool) {
	if len(s) == 0 || len(s) > 20 {
		return 0, false
	}
	n, err := strconv.ParseInt(s, 10, 64)
	return n, err == nil && strconv.FormatInt(n, 10) == s
}

// boundValue accepts exactly one matching payload; binary/non-UTF8 strings
// are intentionally unsupported by this experimental host API.
func boundValue(v Value) (any, int, int, error) {
	fields := 0
	for _, present := range []bool{v.Int != nil, v.Bool != nil, v.String != nil, v.StringBase64 != nil, v.Ints != nil} {
		if present {
			fields++
		}
	}
	if fields == 1 {
		switch v.Type {
		case "int":
			if v.Int != nil {
				if n, ok := boundInt(*v.Int); ok {
					return n, 8, 0, nil
				}
			}
		case "bool":
			if v.Bool != nil {
				return *v.Bool, 1, 0, nil
			}
		case "string":
			if v.String != nil && len(*v.String) <= MaxBoundInputBytes && utf8.ValidString(*v.String) {
				return strings.Clone(*v.String), len(*v.String), 0, nil
			}
		case "ints":
			if v.Ints != nil && len(*v.Ints) <= MaxListLength {
				xs := make(intList, len(*v.Ints))
				for i, s := range *v.Ints {
					n, ok := boundInt(s)
					if !ok {
						return nil, 0, 0, fmt.Errorf("invalid list input")
					}
					xs[i] = n
				}
				return xs, 8 * len(xs), len(xs), nil
			}
		}
	}
	return nil, 0, 0, fmt.Errorf("invalid typed input")
}

// RunBoundContext passes native immutable values into a fresh bytecode VM;
// no input is formatted as source, parsed as code or granted host permissions.
// One logical fuel unit per binding is charged; imported list elements count
// toward the existing cumulative list budget. Input bytes are separately capped.
// Callers must not mutate input maps or pointer payloads during this call.
// On failure no output, values or partial steps are returned.
func RunBoundContext(ctx context.Context, src string, inputs map[string]Value, limits Limits, policy Permissions) (StructuredReport, error) {
	failure := StructuredReport{Schema: "aevrix.result.v1", Status: "error", Error: "bound_execution_failed"}
	if err := executionErr(ctx); err != nil {
		return failure, err
	}
	if err := limits.Validate(); err != nil {
		return failure, err
	}
	if len(inputs) > MaxBoundInputs || len(inputs) > limits.Fuel {
		return failure, fmt.Errorf("input fuel or count limit")
	}
	types := make(map[string]string, len(inputs))
	env := make(map[string]any, len(inputs))
	bytes, elements := 0, 0
	for name, input := range inputs {
		if !boundName(name) {
			return failure, fmt.Errorf("invalid input name")
		}
		v, n, count, err := boundValue(input)
		if err != nil {
			return failure, err
		}
		bytes += len(name) + n
		elements += count
		if bytes > MaxBoundInputBytes || elements > limits.ListElements {
			return failure, fmt.Errorf("input byte or list budget")
		}
		types[name], env[name] = input.Type, v
	}
	if _, err := CheckBound(src, types, policy); err != nil {
		return failure, err
	}
	p, err := Compile(src)
	if err != nil {
		return failure, err
	}
	if err = executionErr(ctx); err != nil {
		return failure, err
	}
	c := &valueCollector{values: make([]Value, 0)}
	v := &vm{ctx: ctx, p: p, left: limits.Fuel - len(inputs), used: len(inputs), listElements: elements, limits: limits, values: c}
	if _, _, err = v.exec(p.main, env); err != nil {
		return failure, err
	}
	if err = executionErr(ctx); err != nil {
		return failure, err
	}
	return StructuredReport{Schema: "aevrix.result.v1", Status: "ok", Steps: v.used, Values: &c.values}, nil
}
