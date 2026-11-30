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
	return checkBoundProgram(src, types, policy, nil)
}

func checkBoundProgram(src string, types map[string]string, policy Permissions, compiled **Program) (Analysis, error) {
	if len(types) > MaxBoundInputs {
		return Analysis{}, fmt.Errorf("input count limit")
	}
	for name, typ := range types {
		if !boundName(name) || (typ != "int" && typ != "bool" && typ != "string" && typ != "ints") {
			return Analysis{}, fmt.Errorf("invalid input schema")
		}
	}
	a, err := checkModeProgram(src, false, types, compiled)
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
	if err != nil {
		return n, false
	}
	// Canonical decimal representation, without a heap-allocated string.
	var scratch [20]byte
	return n, string(strconv.AppendInt(scratch[:0], n, 10)) == s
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
	failure := boundFailure()
	types, env, elements, err := decodeBoundInputs(ctx, inputs, limits)
	if err != nil {
		return failure, err
	}
	p, err := PrepareBound(src, types, policy)
	if err != nil {
		return failure, err
	}
	return p.execute(ctx, env, elements, limits)
}

func boundFailure() StructuredReport {
	return StructuredReport{Schema: "aevrix.result.v1", Status: "error", Error: "bound_execution_failed"}
}

// BoundProgram is an immutable host-authorized program with an exact input schema.
// It may be used concurrently with independent input values and limits.
// Its zero value is invalid. It exposes no arbitrary bytecode loader.
type BoundProgram struct {
	program *Program
	types   map[string]string
}

func PrepareBound(src string, types map[string]string, policy Permissions) (*BoundProgram, error) {
	if len(types) > MaxBoundInputs {
		return nil, fmt.Errorf("input count limit")
	}
	return prepareOwnedBound(src, cloneTypes(types), policy)
}

// prepareOwnedBound takes exclusive ownership of an already private schema.
// checkBoundProgram validates it and the checker clones its working scope.
// Neither callers nor cache metadata may modify a published program's schema.
func prepareOwnedBound(src string, schema map[string]string, policy Permissions) (*BoundProgram, error) {
	var compiled *Program
	if _, err := checkBoundProgram(src, schema, policy, &compiled); err != nil {
		return nil, err
	}
	return &BoundProgram{program: compiled, types: schema}, nil
}

// RunContext revalidates all values, schema, context and per-run limits.
// The authorization established by the trusted host at preparation is immutable.
// Callers must not mutate input maps/payloads during the call.
func (p *BoundProgram) RunContext(ctx context.Context, inputs map[string]Value, limits Limits) (StructuredReport, error) {
	failure := boundFailure()
	if p == nil || p.program == nil {
		return failure, fmt.Errorf("invalid prepared program")
	}
	_, env, elements, err := decodeBoundInputsWithSchema(ctx, inputs, limits, p.types, true)
	if err != nil {
		return failure, err
	}
	return p.execute(ctx, env, elements, limits)
}

func decodeBoundInputs(ctx context.Context, inputs map[string]Value, limits Limits) (map[string]string, map[string]any, int, error) {
	return decodeBoundInputsWithSchema(ctx, inputs, limits, nil, false)
}

func decodeBoundInputsWithSchema(ctx context.Context, inputs map[string]Value, limits Limits, expected map[string]string, prepared bool) (map[string]string, map[string]any, int, error) {
	if err := executionErr(ctx); err != nil {
		return nil, nil, 0, err
	}
	if err := limits.Validate(); err != nil {
		return nil, nil, 0, err
	}
	if len(inputs) > MaxBoundInputs || len(inputs) > limits.Fuel {
		return nil, nil, 0, fmt.Errorf("input fuel or count limit")
	}
	var types map[string]string
	mismatch := prepared && len(inputs) != len(expected)
	if !prepared {
		types = make(map[string]string, len(inputs))
	}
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
		if prepared {
			if expected[name] != input.Type {
				mismatch = true
			}
		} else {
			types[name] = input.Type
		}
		env[name] = v
	}
	// Preserve validation error precedence: reject schema mismatches only after decoding.
	if mismatch {
		return nil, nil, 0, fmt.Errorf("input schema mismatch")
	}
	return types, env, elements, nil
}

func (p *BoundProgram) execute(ctx context.Context, env map[string]any, elements int, limits Limits) (StructuredReport, error) {
	failure := boundFailure()
	if err := executionErr(ctx); err != nil {
		return failure, err
	}
	c := &valueCollector{values: make([]Value, 0)}
	v := &vm{ctx: ctx, p: p.program, left: limits.Fuel - len(env), used: len(env), listElements: elements, limits: limits, values: c}
	if _, _, err := v.exec(p.program.main, env); err != nil {
		return failure, err
	}
	if err := executionErr(ctx); err != nil {
		return failure, err
	}
	return StructuredReport{Schema: "aevrix.result.v1", Status: "ok", Steps: v.used, Values: &c.values}, nil
}
