package core

import (
	"context"
	"fmt"
	"unicode/utf8"
)

// replaceNativeObjectPath builds a new immutable root without changing the
// original or its schema. The caller owns the budget exclusively. Each rebuilt
// ancestor charges its entire logical tree; failures commit neither counter.
// Only constructor-created objects/schemas are supported. No runtime exposure.
func replaceNativeObjectPath(ctx context.Context, root *nativeObject, schema *nativeObjectSchema, path []string, value any, budget *nativeObjectBudget) (*nativeObject, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if budget == nil || !schema.matches(root) {
		return nil, fmt.Errorf("invalid object replacement input")
	}
	f, ok := schema.resolve(path...)
	if !ok || !nativeReplacementMatches(f, value) {
		return nil, fmt.Errorf("object replacement path or type mismatch")
	}
	// Reserve against a private copy before publishing the result. The builder
	// still enforces each individual tree's bounds before retained allocation.
	trial := *budget
	o, err := replaceNativeObject(ctx, root, path, value, &trial)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	*budget = trial
	return o, nil
}

func nativeReplacementMatches(f nativeObjectSchemaField, value any) bool {
	switch f.typ {
	case "int":
		_, ok := value.(int64)
		return ok
	case "bool":
		_, ok := value.(bool)
		return ok
	case "string":
		s, ok := value.(string)
		return ok && len(s) <= maxObjectBytes && utf8.ValidString(s)
	case "object":
		o, ok := value.(*nativeObject)
		return ok && f.child.matches(o)
	}
	return false
}

func replaceNativeObject(ctx context.Context, root *nativeObject, path []string, value any, budget *nativeObjectBudget) (*nativeObject, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	var fields [maxObjectFields]nativeObjectField
	copy(fields[:], root.fields)
	for i, f := range root.fields {
		if f.name != path[0] {
			continue
		}
		if len(path) > 1 {
			child, ok := f.value.(*nativeObject)
			if !ok || child == nil {
				return nil, fmt.Errorf("object replacement path mismatch")
			}
			next, err := replaceNativeObject(ctx, child, path[1:], value, budget)
			if err != nil {
				return nil, err
			}
			value = next
		}
		fields[i].value = value
		return budget.build(fields[:len(root.fields)])
	}
	return nil, fmt.Errorf("object replacement path mismatch")
}
