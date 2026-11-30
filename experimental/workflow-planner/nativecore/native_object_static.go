package core

import (
	"fmt"
	"go/ast"
)

// checkNativeObjectProgram checks the entire privately parsed program, without
// compiling or executing it. The returned types are the top-level bindings,
// not host inputs or runtime values. Canonical structural keys represent
// objects; existing scalar types and function signatures remain unchanged.
func checkNativeObjectProgram(src string) (map[string]string, error) {
	p, err := parseNativeObjectProgram(src, nil)
	if err != nil {
		return nil, err
	}
	c := staticChecker{
		functions:     make(map[string]*function),
		objectSchemas: make(map[string]*nativeObjectSchema),
	}
	return c.checkTypes(p, nil)
}

// Intern only schemas constructed by the bounded recursive schema constructor.
// Identical structural types share a key independent of field declaration order.
func (c *staticChecker) objectLiteralType(v *ast.CompositeLit, env map[string]string, depth int) (string, error) {
	if len(v.Elts) > maxObjectFields {
		return "", fmt.Errorf("object field limit")
	}
	var fields [maxObjectFields]nativeObjectSchemaField
	for i, elem := range v.Elts {
		pair, ok := elem.(*ast.KeyValueExpr)
		if !ok {
			return "", fmt.Errorf("object literal requires named fields")
		}
		name, ok := pair.Key.(*ast.Ident)
		if !ok || !objectFieldName(name.Name) {
			return "", fmt.Errorf("invalid object field name")
		}
		typ, err := c.expr(pair.Value, env, depth+1)
		if err != nil {
			return "", err
		}
		f := nativeObjectSchemaField{name: name.Name, typ: typ}
		if child := c.objectSchemas[typ]; child != nil {
			f.typ, f.child = "object", child
		}
		fields[i] = f
	}
	s, err := newNativeObjectSchema(fields[:len(v.Elts)])
	if err != nil {
		return "", err
	}
	if existing := c.objectSchemas[s.canonical]; existing != nil {
		return existing.canonical, nil
	}
	c.objectSchemas[s.canonical] = s
	return s.canonical, nil
}

// Each selector consumes the exact schema of its receiver. Recursive AST
// checking handles chains, including those through parenthesized expressions.
func (c *staticChecker) objectSelectorType(v *ast.SelectorExpr, env map[string]string, depth int) (string, error) {
	typ, err := c.expr(v.X, env, depth+1)
	if err != nil {
		return "", err
	}
	s := c.objectSchemas[typ]
	if s == nil {
		return "", fmt.Errorf("object selector requires object receiver")
	}
	f, ok := s.resolve(v.Sel.Name)
	if !ok {
		return "", fmt.Errorf("unknown object field %s", v.Sel.Name)
	}
	if f.child != nil {
		return f.child.canonical, nil
	}
	return f.typ, nil
}
