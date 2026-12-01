package core

import (
	"context"
	"fmt"
	"sort"
)

// Private experimental host binding. No public Value, BoundProgram or MCP
// integration. Schemas must originate from the immutable constructors.
// Each import is data only; source is parsed independently.
type nativeObjectBinding struct {
	schema *nativeObjectSchema
	wire string
}

func runNativeObjectBindings(ctx context.Context, src string, bindings map[string]nativeObjectBinding, limits Limits, policy Permissions, nodes, bytes int, engine string) (Result, error) {
	r, err := runNativeObjectBindingsInternal(ctx, src, bindings, limits, policy, nodes, bytes, engine, nil)
	return r.scalar, err
}

func runNativeObjectBindingsInternal(ctx context.Context, src string, bindings map[string]nativeObjectBinding, limits Limits, policy Permissions, nodes, bytes int, engine string, output *nativeObjectOutput) (nativeObjectOutputResult, error) {
	if err := executionErr(ctx); err != nil {
		return nativeObjectOutputResult{}, err
	}
	if err := limits.Validate(); err != nil {
		return nativeObjectOutputResult{}, err
	}
	if engine != "reference" && engine != "bytecode" {
		return nativeObjectOutputResult{}, fmt.Errorf("unsupported private object engine")
	}
	if len(bindings) > MaxBoundInputs || len(bindings) > limits.Fuel {
		return nativeObjectOutputResult{}, fmt.Errorf("input fuel or count limit")
	}
	budget, err := newNativeObjectBudget(nodes, bytes)
	if err != nil {
		return nativeObjectOutputResult{}, err
	}
	c := staticChecker{
		functions: make(map[string]*function),
		objectSchemas: make(map[string]*nativeObjectSchema),
	}
	types := make(map[string]string, len(bindings))
	names := make([]string, 0, len(bindings))
	for name := range bindings {
		names = append(names, name)
	}
	sort.Strings(names)
	wireBytes := 0
	for _, name := range names {
		b := bindings[name]
		s := b.schema
		if !boundName(name) || s == nil || s.canonical == "" || s.depth < 1 || s.depth > maxObjectDepth || s.nodes < 1 || s.nodes > maxObjectNodes {
			return nativeObjectOutputResult{}, fmt.Errorf("invalid private object input schema")
		}
		// Bound aggregate wire bytes, including binding names, before decoding.
		if len(b.wire) > MaxHostOutputBytes-wireBytes-len(name) {
			return nativeObjectOutputResult{}, fmt.Errorf("object input wire byte limit")
		}
		wireBytes += len(name) + len(b.wire)
		types[name] = s.canonical
		registerNativeBindingSchema(c.objectSchemas, s)
	}
	p, err := parseNativeObjectProgram(src, nil)
	if err != nil {
		return nativeObjectOutputResult{}, err
	}
	if err := executionErr(ctx); err != nil {
		return nativeObjectOutputResult{}, err
	}
	finalTypes, err := c.checkTypes(p, types)
	if err != nil {
		return nativeObjectOutputResult{}, err
	}
	if err := authorizeStatements(p, policy); err != nil {
		return nativeObjectOutputResult{}, err
	}
	if output != nil {
		if !policy.AllowEmit {
			return nativeObjectOutputResult{}, ErrPermission
		}
		s := c.objectSchemas[finalTypes[output.name]]
		if output.schema == nil || s == nil || s.canonical != output.schema.canonical {
			return nativeObjectOutputResult{}, fmt.Errorf("private object output schema mismatch")
		}
	}
	if err := executionErr(ctx); err != nil {
		return nativeObjectOutputResult{}, err
	}
	// Both engines use this exact fresh environment and the same remaining
	// object budget. The sorted import order gives deterministic rejection.
	env := make(map[string]any, len(names))
	for _, name := range names {
		b := bindings[name]
		o, err := decodeNativeObjectJSON(ctx, b.wire, b.schema, budget)
		if err != nil {
			return nativeObjectOutputResult{}, err
		}
		env[name] = o
	}
	if err := executionErr(ctx); err != nil {
		return nativeObjectOutputResult{}, err
	}
	fuel := limits.Fuel-len(names)
	if engine == "reference" {
		m := &machine{ctx: ctx, left: fuel, used: len(names), limits: limits, functions: c.functions, objectBudget: budget}
		if _, _, err := m.run(p, env); err != nil {
			return nativeObjectOutputResult{}, err
		}
		if err := executionErr(ctx); err != nil {
			return nativeObjectOutputResult{}, err
		}
		return finishNativeObjectOutput(ctx, env, Result{m.out.String(), m.used}, limits, output)
	}
	b, err := compileStatements(p, nil, true)
	if err != nil {
		return nativeObjectOutputResult{}, err
	}
	if err := executionErr(ctx); err != nil {
		return nativeObjectOutputResult{}, err
	}
	v := &vm{ctx: ctx, p: b, left: fuel, used: len(names), limits: limits, objectBudget: budget}
	if _, _, err := v.exec(b.main, env); err != nil {
		return nativeObjectOutputResult{}, err
	}
	if err := executionErr(ctx); err != nil {
		return nativeObjectOutputResult{}, err
	}
	return finishNativeObjectOutput(ctx, env, Result{v.out.String(), v.used}, limits, output)
}

// Selector chains need each child schema interned, not just the root.
// The trusted schema constructor already bounds recursion and logical nodes.
func registerNativeBindingSchema(dst map[string]*nativeObjectSchema, s *nativeObjectSchema) {
	if dst[s.canonical] != nil {
		return
	}
	dst[s.canonical] = s
	for _, f := range s.fields {
		if f.child != nil {
			registerNativeBindingSchema(dst, f.child)
		}
	}
}
