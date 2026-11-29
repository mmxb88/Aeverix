package core

import (
	"fmt"
	"math"
)

// Builtins are deterministic, have no host access, and share the caller's fuel.
// choose is special: only its selected expression is evaluated.
func builtinArity(name string) int {
	switch name {
	case "min", "max":
		return 2
	case "abs", "len":
		return 1
	case "clamp", "choose":
		return 3
	}
	return 0
}
func builtinType(name string) string {
	if name == "len" {
		return "string"
	}
	return "int"
}
func applyBuiltin(name string, args []any) (any, error) {
	if len(args) != builtinArity(name) || len(args) == 0 || name == "choose" {
		return nil, fmt.Errorf("argument count mismatch")
	}
	for _, a := range args {
		if !hasType(a, builtinType(name)) {
			return nil, fmt.Errorf("argument type mismatch")
		}
	}
	if name == "len" {
		return int64(len(args[0].(string))), nil
	}
	x := args[0].(int64)
	switch name {
	case "abs":
		if x == math.MinInt64 {
			return nil, fmt.Errorf("integer overflow")
		}
		if x < 0 {
			x = -x
		}
		return x, nil
	case "min":
		return min(x, args[1].(int64)), nil
	case "max":
		return max(x, args[1].(int64)), nil
	case "clamp":
		lo, hi := args[1].(int64), args[2].(int64)
		if lo > hi {
			return nil, fmt.Errorf("invalid clamp bounds")
		}
		return min(max(x, lo), hi), nil
	}
	return nil, fmt.Errorf("unknown builtin")
}
