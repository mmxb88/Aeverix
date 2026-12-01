package core

import (
	"fmt"
	"go/ast"
	"text/scanner"
)

type parameter struct{ name, typ string }
type function struct {
	name   string
	params []parameter
	result string
	body   []stmt
}

func reserved(s string) bool {
	if builtinArity(s) != 0 {
		return true
	}
	switch s {
	case "true", "false", "let", "emit", "assert", "repeat", "if", "else", "fn", "return", "int", "bool", "string":
		return true
	}
	return false
}
func (r *reader) name() (string, error) {
	if r.tok != scanner.Ident || reserved(r.text) {
		return "", fmt.Errorf("invalid identifier")
	}
	s := r.text
	r.next()
	return s, nil
}
func (r *reader) typ() (string, error) {
	s := r.text
	switch s {
	case "int", "bool", "string", "ints":
		r.next()
		return s, nil
	}
	return "", fmt.Errorf("unsupported type")
}
func (r *reader) function() (*function, error) {
	f := &function{}
	var e error
	if f.name, e = r.name(); e != nil {
		return nil, e
	}
	if e = r.want('('); e != nil {
		return nil, e
	}
	names := map[string]bool{}
	for r.tok != ')' {
		if len(f.params) >= MaxParameters {
			return nil, fmt.Errorf("parameter limit")
		}
		name, e := r.name()
		if e != nil {
			return nil, e
		}
		if names[name] {
			return nil, fmt.Errorf("duplicate parameter")
		}
		names[name] = true
		if e = r.want(':'); e != nil {
			return nil, e
		}
		typ, e := r.typ()
		if e != nil {
			return nil, e
		}
		f.params = append(f.params, parameter{name, typ})
		if r.tok == ')' {
			break
		}
		if e = r.want(','); e != nil {
			return nil, e
		}
		if r.tok == ')' {
			return nil, fmt.Errorf("trailing comma")
		}
	}
	if e = r.want(')'); e != nil {
		return nil, e
	}
	// Original expression-bodied syntax is an alias for a single return.
	if r.tok == ':' {
		r.next()
		if f.result, e = r.typ(); e != nil {
			return nil, e
		}
		if e = r.want('='); e != nil {
			return nil, e
		}
		pos := sourcePosition{r.s.Position.Line, r.s.Position.Column}
		x, err := r.expression(';')
		if err != nil {
			return nil, err
		}
		r.next()
		f.body = []stmt{{kind: "return", expr: x, pos: pos}}
		return f, nil
	}
	if e = r.want('-'); e != nil {
		return nil, e
	}
	if e = r.want('>'); e != nil {
		return nil, e
	}
	if f.result, e = r.typ(); e != nil {
		return nil, e
	}
	if e = r.want('{'); e != nil {
		return nil, e
	}
	r.inFunction = true
	f.body, e = r.block(1, '}')
	r.inFunction = false
	if e != nil {
		return nil, e
	}
	r.next()
	return f, nil
}
func hasType(v any, typ string) bool {
	switch v.(type) {
	case int64:
		return typ == "int"
	case bool:
		return typ == "bool"
	case string:
		return typ == "string"
	case intList:
		return typ == "ints"
	}
	return false
}
func (m *machine) call(x *ast.CallExpr, env map[string]any, depth int) (any, error) {
	id, ok := x.Fun.(*ast.Ident)
	if !ok || x.Ellipsis.IsValid() {
		return nil, fmt.Errorf("only named local functions supported")
	}
	if m.objectBudget != nil && m.functions[id.Name] == nil && nativeCollectionCall(id.Name) {
		return m.evalCollection(id.Name, x.Args, env, depth)
	}
	if m.objectBudget != nil && m.functions[id.Name] == nil && nativeObjectQueryArity(id.Name) != 0 {
		return m.evalNativeObjectQuery(id.Name, x.Args, env, depth)
	}
	if builtinArity(id.Name) != 0 {
		if !validBuiltinArity(id.Name, len(x.Args)) {
			return nil, fmt.Errorf("argument count mismatch")
		}
		if id.Name == "choose" {
			q, e := m.eval(x.Args[0], env, depth+1)
			if e != nil {
				return nil, e
			}
			b, ok := q.(bool)
			if !ok {
				return nil, fmt.Errorf("choose needs boolean")
			}
			i := 2
			if b {
				i = 1
			}
			return m.eval(x.Args[i], env, depth+1)
		}
		args := make([]any, len(x.Args))
		for i, a := range x.Args {
			v, e := m.eval(a, env, depth+1)
			if e != nil {
				return nil, e
			}
			if !hasType(v, builtinType(id.Name, i)) {
				return nil, fmt.Errorf("argument type mismatch")
			}
			args[i] = v
		}
		return applyBuiltin(id.Name, args, &m.listElements, m.limits.ListElements, func() error {
			var pos sourcePosition
			if m.trace != nil { pos = m.trace.positions[x] }
			return m.tick(traversalEvent(id.Name), pos)
		})
	}
	f := m.functions[id.Name]
	if f == nil {
		return nil, fmt.Errorf("unknown local function %s", id.Name)
	}
	if len(x.Args) != len(f.params) {
		return nil, fmt.Errorf("argument count mismatch")
	}
	if m.calls >= MaxCallDepth {
		return nil, fmt.Errorf("call depth limit")
	}
	m.calls++
	defer func() { m.calls-- }()
	local := make(map[string]any, len(f.params))
	for i, p := range f.params {
		v, e := m.eval(x.Args[i], env, depth+1)
		if e != nil {
			return nil, e
		}
		if !hasType(v, p.typ) {
			return nil, fmt.Errorf("argument type mismatch")
		}
		local[p.name] = v
	}
	v, returned, e := m.run(f.body, local)
	if e != nil {
		return nil, e
	}
	if !returned {
		return nil, fmt.Errorf("missing return")
	}
	if !hasType(v, f.result) {
		return nil, fmt.Errorf("return type mismatch")
	}
	return v, nil
}
