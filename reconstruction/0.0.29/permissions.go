package core

import "errors"

// Permissions is host policy. Its zero value denies language output.
type Permissions struct{ AllowEmit bool }

var ErrPermission = errors.New("permission denied: emit")

// Authorize checks all syntactic statements, including unused functions and
// dead branches, without evaluating expressions. Trusted embedding primitives
// Run, Compile, Cache and GenerateC99 require host authorization separately.
func Authorize(src string, policy Permissions) error {
	p, err := parse(src)
	if err != nil {
		return err
	}
	return authorizeStatements(p, policy)
}

func authorizeStatements(p []stmt, policy Permissions) error {
	if policy.AllowEmit {
		return nil
	}
	var walk func([]stmt) bool
	walk = func(stmts []stmt) bool {
		for _, s := range stmts {
			if s.kind == "emit" || walk(s.yes) || walk(s.no) || (s.fn != nil && walk(s.fn.body)) {
				return true
			}
		}
		return false
	}
	if walk(p) {
		return ErrPermission
	}
	return nil
}
