package core

import (
	"fmt"
	"math"
)

// Builtins are deterministic, have no host access, and share the caller's fuel.
// choose is special: only its selected expression is evaluated.
func builtinArity(name string) int {
	switch name {
	case "ints":
		return -1
	case "min", "max", "at":
		return 2
	case "abs", "len", "count":
		return 1
	case "clamp", "choose":
		return 3
	}
	return 0
}
func builtinType(name string, index int) string {
	if name == "count" || (name == "at" && index == 0) {
		return "ints"
	}
	if name == "len" {
		return "string"
	}
	return "int"
}
func validBuiltinArity(name string, n int) bool {
	if name == "ints" {
		return n >= 0 && n <= MaxListLength
	}
	return builtinArity(name) > 0 && builtinArity(name) == n
}
func applyBuiltin(name string, args []any, used *int, limit int) (any, error) {
	if !validBuiltinArity(name, len(args)) || name == "choose" {
		return nil, fmt.Errorf("argument count mismatch")
	}
	for i, a := range args {
		if !hasType(a, builtinType(name, i)) {
			return nil, fmt.Errorf("argument type mismatch")
		}
	}
	if name == "ints" {
		if len(args) > limit-*used {
			return nil, fmt.Errorf("list element budget exhausted")
		}
		xs := make(intList, len(args))
		for i, a := range args {
			xs[i] = a.(int64)
		}
		*used += len(xs)
		return xs, nil
	}
	if name == "count" {
		return int64(len(args[0].(intList))), nil
	}
	if name == "at" {
		xs := args[0].(intList)
		i := args[1].(int64)
		if i < 0 || i >= int64(len(xs)) {
			return nil, fmt.Errorf("list index out of bounds")
		}
		return xs[i], nil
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
