package core

import (
	"fmt"
	"go/ast"
)

// parseNativeObjectProgram is a private syntax-only entry point. No public
// interpreter, checker, compiler, backend, bound input or MCP path uses it.
// The Go AST is an internal carrier; no Go compilation or execution occurs.
func parseNativeObjectProgram(src string, positions map[ast.Expr]sourcePosition) ([]stmt, error) {
	return parseProgramMode(src, positions, false, true)
}

// Validate named fields on synthetic composite literals before returning the
// AST. Types of field expressions, cumulative costs, and selector resolution
// remain the responsibility of the future checker and VM.
func validateNativeObjectSyntax(x ast.Expr) error {
	var err error
	ast.Inspect(x, func(n ast.Node) bool {
		if err != nil {
			return false
		}
		switch v := n.(type) {
		case *ast.CompositeLit:
			typ, ok := v.Type.(*ast.StructType)
			if !ok || typ.Fields == nil || len(typ.Fields.List) != 0 {
				err = fmt.Errorf("unsupported object literal")
				return false
			}
			if len(v.Elts) > maxObjectFields {
				err = fmt.Errorf("object field limit")
				return false
			}
			var names [maxObjectFields]string
			for i, elem := range v.Elts {
				pair, ok := elem.(*ast.KeyValueExpr)
				if !ok {
					err = fmt.Errorf("object literal requires named fields")
					return false
				}
				name, ok := pair.Key.(*ast.Ident)
				if !ok || !objectFieldName(name.Name) {
					err = fmt.Errorf("invalid object field name")
					return false
				}
				for _, prev := range names[:i] {
					if prev == name.Name {
						err = fmt.Errorf("duplicate object field")
						return false
					}
				}
				names[i] = name.Name
			}
		case *ast.SelectorExpr:
			if !objectFieldName(v.Sel.Name) {
				err = fmt.Errorf("invalid object selector")
				return false
			}
		}
		return true
	})
	return err
}
