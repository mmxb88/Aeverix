package core

import (
	"fmt"
	"go/ast"
)

// Both public static checking and public bytecode lowering use this narrow
// boundary. Do not enable full static checking in Compile: historical ordinary
// errors may deliberately be deferred until execution. A name declared as a
// local function retains its existing precedence, even a forward declaration.
//
// Inspect all syntactic branches and function bodies, including expressions
// the legacy lowerer would trap or skip. Parser source, token and nesting
// limits already bound the tree. Literal strings, variables and comments
// are not calls. This is not an authorization check for private engines.
func rejectPublicNativeCalls(p []stmt) error {
	var locals map[string]struct{}
	for _, s := range p {
		if s.fn != nil {
			if locals == nil {
				locals = make(map[string]struct{})
			}
			locals[s.fn.name] = struct{}{}
		}
	}
	var walk func([]stmt) error
	walk = func(stmts []stmt) error {
		for _, s := range stmts {
			if s.expr != nil {
				var rejected string
				ast.Inspect(s.expr, func(n ast.Node) bool {
					if rejected != "" {
						return false
					}
					call, ok := n.(*ast.CallExpr)
					if !ok {
						return true
					}
					// A parenthesized callee cannot hide a private name.
					// Ordinary unsupported call forms retain legacy behavior.
					id, ok := ast.Unparen(call.Fun).(*ast.Ident)
					if !ok {
						return true
					}
					if _, local := locals[id.Name]; local {
						return true
					}
					if nativeObjectQueryArity(id.Name) != 0 || nativeCollectionCall(id.Name) {
						rejected = id.Name
						return false
					}
					return true
				})
				if rejected != "" {
					return fmt.Errorf("private operation %s not available in public programs", rejected)
				}
			}
			if err := walk(s.yes); err != nil {
				return err
			}
			if err := walk(s.no); err != nil {
				return err
			}
			if s.fn != nil {
				if err := walk(s.fn.body); err != nil {
					return err
				}
			}
		}
		return nil
	}
	return walk(p)
}
