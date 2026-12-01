package core

import (
	"fmt"
	"go/ast"
	"go/token"
	"strconv"
)

// Analysis describes the statically checked subset. Counts are syntactic, not
// runtime costs. RequiredPermissions is conservative, including unused functions.
type Analysis struct {
	Instructions        int      `json:"instructions"`
	Variables           int      `json:"variables"`
	Functions           int      `json:"functions"`
	RequiredPermissions []string `json:"required_permissions"`
}

type staticChecker struct {
	functions map[string]*function
	info      Analysis
	emit      bool
	positions map[ast.Expr]sourcePosition
	objectSchemas map[string]*nativeObjectSchema // nil in the public checker
}

// Check validates all branches and function bodies without evaluating any program
// expression or invoking any runtime. Arithmetic faults depending on values are
// runtime errors; successful analysis does not guarantee successful execution.
func Check(src string) (Analysis, error) {
	return checkMode(src, false)
}

func checkMode(src string, diagnostic bool) (Analysis, error) {
	return checkModeInputs(src, diagnostic, nil)
}

func checkModeInputs(src string, diagnostic bool, inputs map[string]string) (Analysis, error) {
	return checkModeProgram(src, diagnostic, inputs, nil)
}

func checkModeProgram(src string, diagnostic bool, inputs map[string]string, compiled **Program) (Analysis, error) {
	var positions map[ast.Expr]sourcePosition
	if diagnostic { positions = make(map[ast.Expr]sourcePosition) }
	p, err := parseMode(src, positions, diagnostic)
	if err != nil {
		return Analysis{}, err
	}
	c := staticChecker{functions: map[string]*function{}, positions: positions}
	if _, err := c.checkTypes(p, inputs); err != nil {
		return Analysis{}, err
	}
	// Count actual compiled opcodes, including ticks, branches and function bodies.
	// Compile does not execute the program; static traversal above rejects deferred traps.
	prog, err := Compile(src)
	if err != nil {
		return Analysis{}, err
	}
	c.info.Instructions = len(prog.main)
	for _, f := range prog.funcs {
		c.info.Instructions += len(f.code)
	}
	c.info.RequiredPermissions = []string{}
	if c.emit {
		c.info.RequiredPermissions = append(c.info.RequiredPermissions, "emit")
	}
	if compiled != nil { *compiled = prog }
	return c.info, nil
}

func (c *staticChecker) checkTypes(p []stmt, inputs map[string]string) (map[string]string, error) {
	if c.objectSchemas == nil {
		if err := rejectPublicNativeCalls(p); err != nil {
			return nil, err
		}
	}
	for _, s := range p {
		if f := s.fn; f != nil {
			if c.functions[f.name] != nil {
				return nil, c.located(fmt.Errorf("duplicate function %s", f.name), s.pos)
			}
			c.functions[f.name] = f
			c.info.Functions++
		}
	}
	for _, s := range p {
		if f := s.fn; f != nil {
			env := map[string]string{}
			for _, a := range f.params {
				// Runtime parameter bindings may coincide with function names, but let bindings may not.
				env[a.name] = a.typ
				c.info.Variables++
			}
			returns, e := c.block(f.body, env, f.result)
			if e != nil {
				return nil, fmt.Errorf("function %s: %w", f.name, e)
			}
			if !returns {
				return nil, c.located(fmt.Errorf("function %s: missing return on some path", f.name), s.pos)
			}
		}
	}
	for name := range inputs {
		if c.functions[name] != nil { return nil, fmt.Errorf("input conflicts with function") }
	}
	env := cloneTypes(inputs)
	if _, err := c.block(p, env, ""); err != nil {
		return nil, err
	}
	return env, nil
}

func (c *staticChecker) expr(x ast.Expr, env map[string]string, depth int) (typ string, err error) {
	if c.positions != nil { defer func() { if err != nil { err = c.located(err, c.positions[x]) } }() }
	if depth > 64 {
		return "", fmt.Errorf("expression nesting limit")
	}
	bad := func() (string, error) { return "", fmt.Errorf("unsupported expression or type") }
	switch v := x.(type) {
	case *ast.CompositeLit:
		if c.objectSchemas == nil {
			return bad()
		}
		return c.objectLiteralType(v, env, depth)
	case *ast.SelectorExpr:
		if c.objectSchemas == nil {
			return bad()
		}
		return c.objectSelectorType(v, env, depth)
	case *ast.ParenExpr:
		return c.expr(v.X, env, depth+1)
	case *ast.Ident:
		if v.Name == "true" || v.Name == "false" {
			return "bool", nil
		}
		if typ, ok := env[v.Name]; ok {
			return typ, nil
		}
		return "", fmt.Errorf("undefined %s", v.Name)
	case *ast.BasicLit:
		switch v.Kind {
		case token.INT:
			_, e := strconv.ParseInt(v.Value, 10, 64)
			return "int", e
		case token.STRING:
			_, e := strconv.Unquote(v.Value)
			return "string", e
		}
	case *ast.UnaryExpr:
		typ, e := c.expr(v.X, env, depth+1)
		if e != nil {
			return "", e
		}
		if v.Op == token.NOT && typ == "bool" || v.Op == token.SUB && typ == "int" {
			return typ, nil
		}
	case *ast.BinaryExpr:
		a, e := c.expr(v.X, env, depth+1)
		if e != nil {
			return "", e
		}
		b, e := c.expr(v.Y, env, depth+1)
		if e != nil {
			return "", e
		}
		if a != b {
			return "", fmt.Errorf("operand type mismatch")
		}
		switch v.Op {
		case token.EQL, token.NEQ:
			if a != "ints" && c.objectSchemas[a] == nil && !nativeCollectionType(a) {
				return "bool", nil
			}
		case token.LAND, token.LOR:
			if a == "bool" {
				return "bool", nil
			}
		case token.LSS, token.LEQ, token.GTR, token.GEQ:
			if a == "int" {
				return "bool", nil
			}
		case token.ADD, token.SUB, token.MUL, token.QUO, token.REM:
			if a == "int" {
				return "int", nil
			}
		}
	case *ast.CallExpr:
		id, ok := v.Fun.(*ast.Ident)
		if !ok || v.Ellipsis.IsValid() {
			return "", fmt.Errorf("only named local functions supported")
		}
		if c.objectSchemas != nil && c.functions[id.Name] == nil && nativeCollectionCall(id.Name) {
			return c.collectionType(id.Name, v.Args, env, depth)
		}
		if c.objectSchemas != nil && c.functions[id.Name] == nil && nativeObjectQueryArity(id.Name) != 0 {
			return c.nativeObjectQueryType(id.Name, v.Args, env, depth)
		}
		if builtinArity(id.Name) != 0 {
			if !validBuiltinArity(id.Name, len(v.Args)) {
				return "", fmt.Errorf("argument count mismatch")
			}
			types := make([]string, len(v.Args))
			for i, a := range v.Args {
				typ, e := c.expr(a, env, depth+1)
				if e != nil {
					return "", e
				}
				types[i] = typ
			}
			if id.Name == "choose" {
				if types[0] != "bool" {
					return "", fmt.Errorf("choose needs boolean")
				}
				if types[1] != types[2] {
					return "", fmt.Errorf("choose branch type mismatch")
				}
				return types[1], nil
			}
			for i, typ := range types {
				if typ != builtinType(id.Name, i) {
					return "", fmt.Errorf("argument type mismatch")
				}
			}
			if id.Name == "ints" {
				return "ints", nil
			}
			return "int", nil
		}
		f := c.functions[id.Name]
		if f == nil {
			return "", fmt.Errorf("unknown local function %s", id.Name)
		}
		if len(v.Args) != len(f.params) {
			return "", fmt.Errorf("argument count mismatch")
		}
		for i, a := range v.Args {
			typ, e := c.expr(a, env, depth+1)
			if e != nil {
				return "", e
			}
			if typ != f.params[i].typ {
				return "", fmt.Errorf("argument type mismatch")
			}
		}
		return f.result, nil
	}
	return bad()
}

func cloneTypes(env map[string]string) map[string]string {
	out := make(map[string]string, len(env))
	for k, v := range env {
		out[k] = v
	}
	return out
}
func (c *staticChecker) block(p []stmt, env map[string]string, result string) (ret bool, err error) {
	var pos sourcePosition
	if c.positions != nil { defer func() { if err != nil { err = c.located(err, pos) } }() }
	returned := false
	for _, s := range p {
		pos = s.pos
		if s.kind == "fn" {
			continue
		}
		typ, e := c.expr(s.expr, env, 0)
		if e != nil {
			return false, e
		}
		switch s.kind {
		case "let":
			if reserved(s.name) || c.functions[s.name] != nil {
				return false, fmt.Errorf("reserved name")
			}
			if _, ok := env[s.name]; ok {
				return false, fmt.Errorf("duplicate name")
			}
			env[s.name] = typ
			c.info.Variables++
		case "emit":
			if c.objectSchemas[typ] != nil || nativeCollectionType(typ) {
				return false, fmt.Errorf("object output not supported")
			}
			c.emit = true
		case "assert":
			if typ != "bool" {
				return false, fmt.Errorf("assert needs boolean")
			}
		case "return":
			if typ != result {
				return false, fmt.Errorf("return type mismatch")
			}
			returned = true
		case "repeat":
			if typ != "int" {
				return false, fmt.Errorf("repeat needs integer")
			}
			if _, e := c.block(s.yes, cloneTypes(env), result); e != nil {
				return false, e
			}
			// A loop may execute zero times; it does not prove a return.
		case "if":
			if typ != "bool" {
				return false, fmt.Errorf("if needs boolean")
			}
			a, e := c.block(s.yes, cloneTypes(env), result)
			if e != nil {
				return false, e
			}
			b, e := c.block(s.no, cloneTypes(env), result)
			if e != nil {
				return false, e
			}
			returned = returned || (a && b)
		default:
			return false, fmt.Errorf("unsupported statement")
		}
	}
	return returned, nil
}
