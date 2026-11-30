package core

import (
	"fmt"
	"go/token"
	"math"
)

// Builtins are deterministic, have no host access, and share the caller's fuel.
// choose is special: only its selected expression is evaluated.
func builtinArity(name string) int {
	switch name {
	case "ints":
		return -1
	case "min", "max", "at", "list_index", "list_frequency":
		return 2
	case "abs", "len", "count", "list_sum", "list_min", "list_max":
		return 1
	case "clamp", "choose":
		return 3
	}
	return 0
}
func builtinType(name string, index int) string {
	if name == "count" || listReduction(name) || ((name == "at" || name == "list_index" || name == "list_frequency") && index == 0) {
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
func applyBuiltin(name string, args []any, used *int, limit int, charge func() error) (any, error) {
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
	if listReduction(name) {
		return reduceList(name, args[0].(intList), charge)
	}
	if name == "list_index" || name == "list_frequency" {
		return searchList(name, args[0].(intList), args[1].(int64), charge)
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

// Each visited list element consumes one additional logical instruction.
func listReduction(name string) bool {
 return name == "list_sum" || name == "list_min" || name == "list_max"
}
func reduceList(name string, xs intList, charge func() error) (any, error) {
 if len(xs) == 0 && name != "list_sum" { return nil, fmt.Errorf("empty list reduction") }
 var result int64
 for i, x := range xs {
  if err := charge(); err != nil { return nil, err }
  switch name {
  case "list_sum":
   next, err := fastBinary(token.ADD, result, x)
   if err != nil { return nil, err }
   result = next.(int64)
  case "list_min":
   if i == 0 || x < result { result = x }
  case "list_max":
   if i == 0 || x > result { result = x }
  }
 }
 return result, nil
}

// Search counts each visited element, including the first matching element.
// A missing index is -1; frequency always scans the full list.
func searchList(name string, xs intList, target int64, charge func() error) (any, error) {
 var result int64
 for i, x := range xs {
  if err := charge(); err != nil { return nil, err }
  if x == target {
   if name == "list_index" { return int64(i), nil }
   result++
  }
 }
 if name == "list_index" { return int64(-1), nil }
 return result, nil
}
