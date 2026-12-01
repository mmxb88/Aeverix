package core

import (
	"context"
	"fmt"
)

// editNativeObjectPath adds or removes an exact field, rebuilding only its
// ancestors and their schemas. Inputs must be constructor-created. The
// caller exclusively owns the budget. No result or charge escapes on failure.
// For removal, field and value must be zero and nil respectively.
func editNativeObjectPath(ctx context.Context, root *nativeObject, schema *nativeObjectSchema, path []string, add bool, field nativeObjectSchemaField, value any, budget *nativeObjectBudget) (*nativeObject, *nativeObjectSchema, error) {
	if err := executionErr(ctx); err != nil {
		return nil, nil, err
	}
	if budget == nil || !schema.matches(root) || len(path) == 0 || len(path) > maxObjectDepth {
		return nil, nil, fmt.Errorf("invalid object edit input")
	}
	for _, name := range path {
		if !objectFieldName(name) {
			return nil, nil, fmt.Errorf("invalid object edit path")
		}
	}
	if add {
		if field.name != path[len(path)-1] || !nativeReplacementMatches(field, value) {
			return nil, nil, fmt.Errorf("invalid object addition")
		}
	} else if field != (nativeObjectSchemaField{}) || value != nil {
		return nil, nil, fmt.Errorf("invalid object removal")
	}
	trial := *budget
	o, s, err := editNativeObject(ctx, root, schema, path, add, field, value, &trial)
	if err != nil {
		return nil, nil, err
	}
	if !s.matches(o) {
		return nil, nil, fmt.Errorf("object edit schema mismatch")
	}
	if err := executionErr(ctx); err != nil {
		return nil, nil, err
	}
	*budget = trial
	return o, s, nil
}

func editNativeObject(ctx context.Context, root *nativeObject, schema *nativeObjectSchema, path []string, add bool, field nativeObjectSchemaField, value any, budget *nativeObjectBudget) (*nativeObject, *nativeObjectSchema, error) {
	if err := executionErr(ctx); err != nil {
		return nil, nil, err
	}
	var fields [maxObjectFields]nativeObjectField
	var types [maxObjectFields]nativeObjectSchemaField
	n := len(root.fields)
	copy(fields[:], root.fields)
	copy(types[:], schema.fields)
	index := -1
	for i, f := range fields[:n] {
		if f.name == path[0] {
			index = i
			break
		}
	}
	if len(path) > 1 {
		if index < 0 || types[index].child == nil {
			return nil, nil, fmt.Errorf("object edit parent missing")
		}
		child, ok := fields[index].value.(*nativeObject)
		if !ok || child == nil {
			return nil, nil, fmt.Errorf("object edit parent mismatch")
		}
		o, s, err := editNativeObject(ctx, child, types[index].child, path[1:], add, field, value, budget)
		if err != nil {
			return nil, nil, err
		}
		fields[index].value, types[index].child = o, s
	} else if add {
		if index >= 0 || n == maxObjectFields {
			return nil, nil, fmt.Errorf("object addition field exists or limit reached")
		}
		fields[n], types[n] = nativeObjectField{name: field.name, value: value}, field
		n++
	} else {
		if index < 0 {
			return nil, nil, fmt.Errorf("object removal field missing")
		}
		copy(fields[index:], fields[index+1:n])
		copy(types[index:], types[index+1:n])
		n--
	}
	s, err := newNativeObjectSchema(types[:n])
	if err != nil {
		return nil, nil, err
	}
	o, err := budget.build(fields[:n])
	if err != nil {
		return nil, nil, err
	}
	return o, s, nil
}
