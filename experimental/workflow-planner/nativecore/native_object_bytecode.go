package core

import (
	"context"
	"fmt"
	"go/ast"
)

// nativeObjectBytecode is private, never a public Program result, cache entry,
// wire format or backend image. It contains only checked, authorized code.
type nativeObjectBytecode struct {
	program *Program
}

func compileNativeObjectProgram(ctx context.Context, src string, policy Permissions) (*nativeObjectBytecode, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	p, err := parseNativeObjectProgram(src, nil)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	c := staticChecker{
		functions: make(map[string]*function),
		objectSchemas: make(map[string]*nativeObjectSchema),
	}
	if _, err := c.checkTypes(p, nil); err != nil {
		return nil, err
	}
	if err := authorizeStatements(p, policy); err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	b, err := compileStatements(p, nil, true)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	return &nativeObjectBytecode{program: b}, nil
}

func runNativeObjectBytecode(ctx context.Context, src string, limits Limits, policy Permissions, nodes, bytes int) (Result, error) {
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
	p, err := compileNativeObjectProgram(ctx, src, policy)
	if err != nil {
		return Result{}, err
	}
	return p.executeBudget(ctx, limits, budget)
}

// Reusing an authorized immutable program never reuses execution state.
// The private caller supplies a fresh budget for each execution.
func (p *nativeObjectBytecode) execute(ctx context.Context, limits Limits, nodes, bytes int) (Result, error) {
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
	return p.executeBudget(ctx, limits, budget)
}

func (p *nativeObjectBytecode) executeBudget(ctx context.Context, limits Limits, budget *nativeObjectBudget) (Result, error) {
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	if p == nil || p.program == nil || p.program.funcs == nil || budget == nil {
		return Result{}, fmt.Errorf("invalid program")
	}
	v := &vm{ctx: ctx, p: p.program, left: limits.Fuel, limits: limits, objectBudget: budget}
	if _, _, err := v.exec(p.program.main, make(map[string]any)); err != nil {
		return Result{}, err
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	return Result{v.out.String(), v.used}, nil
}

// The enclosing compiler expression already emitted its logical tick.
// Compile field values in source order; the names are immutable operands.
func (c *compiler) nativeObject(v *ast.CompositeLit, depth int) {
	if len(v.Elts) > maxObjectFields {
		c.trap("object field limit")
		return
	}
	names := make([]string, len(v.Elts))
	for i, elem := range v.Elts {
		pair, ok := elem.(*ast.KeyValueExpr)
		if !ok {
			c.trap("object literal requires named fields")
			return
		}
		name, ok := pair.Key.(*ast.Ident)
		if !ok || !objectFieldName(name.Name) {
			c.trap("invalid object field name")
			return
		}
		names[i] = name.Name
		c.expr(pair.Value, depth+1)
	}
	c.add(instruction{op: opNativeObject, n: len(names), value: names})
}

// Field evaluation already consumed fuel. Reserve the complete logical tree
// with the very same constructor as the interpreter, then release stack slots.
func (v *vm) buildNativeObject(names []string, values []any) (*nativeObject, error) {
	if err := executionErr(v.ctx); err != nil {
		return nil, err
	}
	if len(names) != len(values) || len(names) > maxObjectFields {
		return nil, fmt.Errorf("invalid bytecode state")
	}
	var fields [maxObjectFields]nativeObjectField
	for i, name := range names {
		fields[i] = nativeObjectField{name: name, value: values[i]}
	}
	o, err := v.objectBudget.build(fields[:len(names)])
	if err != nil {
		return nil, err
	}
	if err := executionErr(v.ctx); err != nil {
		return nil, err
	}
	return o, nil
}
