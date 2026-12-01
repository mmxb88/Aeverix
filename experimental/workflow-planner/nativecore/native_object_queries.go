package core

import (
	"fmt"
	"go/ast"
)

// Private read-only queries. These names are NOT globally reserved or added to
// the legacy builtin table. Existing local functions always take precedence.
func nativeObjectQueryArity(name string) int {
	switch name {
	case "object_field_count", "object_node_count", "object_logical_bytes":
		return 1
	case "object_has":
		return 2
	}
	return 0
}

func (c *staticChecker) nativeObjectQueryType(name string, args []ast.Expr, env map[string]string, depth int) (string, error) {
	if len(args) != nativeObjectQueryArity(name) {
		return "", fmt.Errorf("argument count mismatch")
	}
	t, err := c.expr(args[0], env, depth+1)
	if err != nil {
		return "", err
	}
	if c.objectSchemas[t] == nil {
		return "", fmt.Errorf("object query requires object")
	}
	if name == "object_has" {
		t, err = c.expr(args[1], env, depth+1)
		if err != nil {
			return "", err
		}
		if t != "string" {
			return "", fmt.Errorf("object query requires string field name")
		}
		return "bool", nil
	}
	return "int", nil
}

func (m *machine) evalNativeObjectQuery(name string, exprs []ast.Expr, env map[string]any, depth int) (any, error) {
	if len(exprs) != nativeObjectQueryArity(name) {
		return nil, fmt.Errorf("argument count mismatch")
	}
	var args [2]any
	for i, x := range exprs {
		a, err := m.eval(x, env, depth+1)
		if err != nil {
			return nil, err
		}
		args[i] = a
	}
	return applyNativeObjectQuery(name, args[:len(exprs)])
}

func (c *compiler) nativeObjectQuery(name string, args []ast.Expr, depth int) {
	if len(args) != nativeObjectQueryArity(name) {
		c.trap("argument count mismatch")
		return
	}
	for _, a := range args {
		c.expr(a, depth+1)
	}
	c.add(instruction{op: opNativeObjectQuery, name: name, n: len(args)})
}

// All callers are private, statically checked engines. The counters were
// computed by the immutable constructor. No new object or retained storage,
// no host access, and no extra fuel beyond the call and argument expressions.
// The field lookup is bounded by the existing 16-field/64-byte name limits.
func applyNativeObjectQuery(name string, args []any) (any, error) {
	if nativeObjectQueryArity(name) == 0 || len(args) != nativeObjectQueryArity(name) {
		return nil, fmt.Errorf("argument count mismatch")
	}
	o, ok := args[0].(*nativeObject)
	if !ok || o == nil {
		return nil, fmt.Errorf("object query requires object")
	}
	switch name {
	case "object_field_count":
		return int64(len(o.fields)), nil
	case "object_node_count":
		return int64(o.nodes), nil
	case "object_logical_bytes":
		return int64(o.bytes), nil
	case "object_has":
		field, ok := args[1].(string)
		if !ok {
			return nil, fmt.Errorf("object query requires string field name")
		}
		if !objectFieldName(field) {
			return nil, fmt.Errorf("invalid object query field name")
		}
		_, found := o.lookup(field)
		return found, nil
	}
	return nil, fmt.Errorf("unknown object query")
}
