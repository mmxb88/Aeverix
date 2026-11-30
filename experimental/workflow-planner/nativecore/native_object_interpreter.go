package core

import (
	"context"
	"fmt"
	"go/ast"
)

// runNativeObjectProgram is private and does not call a public compiler,
// cache, scheduler or MCP adapter. Only a completely checked and authorized
// syntax tree is executed; object limits are host-owned and per execution.
// Errors, including cancellation, return the zero Result, never partial output.
// Objects cannot be emitted directly or supplied by the host in this stage.
func runNativeObjectProgram(ctx context.Context, src string, limits Limits, policy Permissions, nodes, bytes int) (Result, error) {
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	if err := limits.Validate(); err != nil {
		return Result{}, err
	}
	budget, err := newNativeObjectBudget(nodes, bytes)
	if err != nil {
		return Result{}, err
	}
	p, err := parseNativeObjectProgram(src, nil)
	if err != nil {
		return Result{}, err
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	c := staticChecker{
		functions:     make(map[string]*function),
		objectSchemas: make(map[string]*nativeObjectSchema),
	}
	if _, err := c.checkTypes(p, nil); err != nil {
		return Result{}, err
	}
	if err := authorizeStatements(p, policy); err != nil {
		return Result{}, err
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	m := &machine{
		ctx: ctx, left: limits.Fuel, limits: limits,
		functions: c.functions, objectBudget: budget,
	}
	if _, _, err := m.run(p, make(map[string]any)); err != nil {
		return Result{}, err
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	return Result{m.out.String(), m.used}, nil
}

// The surrounding eval already charged one tick for the object expression.
// Each field value is evaluated in source order and consumes its normal
// expression fuel. The bounded constructor reserves the entire logical tree
// before retaining storage. Nested children are charged again in each new
// parent occurrence, including aliases; mere references and reads are free
// of object allocation charges, not free of instruction charges.
func (m *machine) evalNativeObject(v *ast.CompositeLit, env map[string]any, depth int) (any, error) {
	if len(v.Elts) > maxObjectFields {
		return nil, fmt.Errorf("object field limit")
	}
	var fields [maxObjectFields]nativeObjectField
	for i, elem := range v.Elts {
		pair, ok := elem.(*ast.KeyValueExpr)
		if !ok {
			return nil, fmt.Errorf("object literal requires named fields")
		}
		name, ok := pair.Key.(*ast.Ident)
		if !ok || !objectFieldName(name.Name) {
			return nil, fmt.Errorf("invalid object field name")
		}
		value, err := m.eval(pair.Value, env, depth+1)
		if err != nil {
			return nil, err
		}
		fields[i] = nativeObjectField{name: name.Name, value: value}
	}
	if err := executionErr(m.ctx); err != nil {
		return nil, err
	}
	o, err := m.objectBudget.build(fields[:len(v.Elts)])
	if err != nil {
		return nil, err
	}
	if err := executionErr(m.ctx); err != nil {
		return nil, err
	}
	return o, nil
}

// Each selector and its receiver consume their own expression ticks.
// Lookup uses the immutable object, not reflection or dynamic host access.
func (m *machine) evalNativeSelector(v *ast.SelectorExpr, env map[string]any, depth int) (any, error) {
	value, err := m.eval(v.X, env, depth+1)
	if err != nil {
		return nil, err
	}
	o, ok := value.(*nativeObject)
	if !ok || o == nil {
		return nil, fmt.Errorf("object selector requires object receiver")
	}
	result, ok := o.lookup(v.Sel.Name)
	if !ok {
		return nil, fmt.Errorf("unknown object field %s", v.Sel.Name)
	}
	return result, nil
}
