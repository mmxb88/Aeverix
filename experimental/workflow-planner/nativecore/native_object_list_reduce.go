package core

import (
	"context"
	"fmt"
	"math"
)

// findNativeObjectList returns the first matching index, or -1 if absent.
// Only exact scalar equality is supported. A failed search returns zero and
// an error, not a usable index. Each inspected row consumes one fuel unit.
func findNativeObjectList(ctx context.Context, l *nativeObjectList, path []string, target any, charge func() error) (int, error) {
	if err := executionErr(ctx); err != nil { return 0, err }
	if l == nil || l.schema == nil || charge == nil { return 0, fmt.Errorf("invalid object list search") }
	f, ok := l.schema.resolve(path...)
	if !ok || f.typ == "object" || !nativeReplacementMatches(f, target) { return 0, fmt.Errorf("object list search path or type mismatch") }
	for i, o := range l.items {
		if err := executionErr(ctx); err != nil { return 0, err }
		if err := charge(); err != nil { return 0, err }
		v, ok := o.lookup(path...)
		if !ok { return 0, fmt.Errorf("object list search path missing") }
		if v == target {
			if err := executionErr(ctx); err != nil { return 0, err }
			return i, nil
		}
	}
	if err := executionErr(ctx); err != nil { return 0, err }
	return -1, nil
}

// reduceNativeObjectList reduces one integer property, in source order.
// Sum checks each intermediate result for signed 64-bit overflow. Min and max
// reject empty collections; empty sum is zero. No object allocation or charge
// is needed. Cancellation and fuel exhaustion discard the partial accumulator.
func reduceNativeObjectList(ctx context.Context, l *nativeObjectList, path []string, op string, charge func() error) (int64, error) {
	if err := executionErr(ctx); err != nil { return 0, err }
	if l == nil || l.schema == nil || charge == nil { return 0, fmt.Errorf("invalid object list reduction") }
	if op != "sum" && op != "min" && op != "max" { return 0, fmt.Errorf("unknown object list reduction") }
	f, ok := l.schema.resolve(path...)
	if !ok || f.typ != "int" { return 0, fmt.Errorf("object list reduction requires integer path") }
	if len(l.items) == 0 && op != "sum" { return 0, fmt.Errorf("empty object list reduction") }
	var result int64
	for i, o := range l.items {
		if err := executionErr(ctx); err != nil { return 0, err }
		if err := charge(); err != nil { return 0, err }
		v, ok := o.lookup(path...)
		x, valid := v.(int64)
		if !ok || !valid { return 0, fmt.Errorf("object list reduction path mismatch") }
		switch op {
		case "sum":
			if x > 0 && result > math.MaxInt64-x || x < 0 && result < math.MinInt64-x { return 0, fmt.Errorf("integer overflow") }
			result += x
		case "min":
			if i == 0 || x < result { result = x }
		case "max":
			if i == 0 || x > result { result = x }
		}
	}
	if err := executionErr(ctx); err != nil { return 0, err }
	return result, nil
}
