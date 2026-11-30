package core

import (
	"context"
)

// EnginePlan is a deterministic syntactic estimate, not a performance promise.
// It never executes source and never selects an external compiler or isolation.
type EnginePlan struct {
	Schema     string `json:"schema"`
	Engine     string `json:"engine"`
	Reason     string `json:"reason"`
	Statements int    `json:"statements"`
}

const AutoStatementThreshold = 32

// PlanEngine validates host limits and permissions before selecting a direct
// engine. Dead branches and declarations are counted conservatively. It does
// not statically type-check: that remains an explicit host option.
func PlanEngine(ctx context.Context, src string, limits Limits, policy Permissions) (EnginePlan, error) {
	if err := executionErr(ctx); err != nil {
		return EnginePlan{}, err
	}
	if err := limits.Validate(); err != nil {
		return EnginePlan{}, err
	}
	p, err := parse(src)
	if err != nil {
		return EnginePlan{}, err
	}
	if err = authorizeStatements(p, policy); err != nil {
		return EnginePlan{}, err
	}
	plan := EnginePlan{Schema: "aevrix.plan.v1", Engine: "reference", Reason: "small_program"}
	var loop, fn bool
	var walk func([]stmt)
	walk = func(stmts []stmt) {
		for _, s := range stmts {
			plan.Statements++
			if s.kind == "repeat" {
				loop = true
			}
			if s.fn != nil {
				fn = true
				walk(s.fn.body)
			}
			walk(s.yes)
			walk(s.no)
		}
	}
	walk(p)
	switch {
	case loop:
		plan.Engine, plan.Reason = "bytecode", "repeat"
	case fn:
		plan.Engine, plan.Reason = "bytecode", "function"
	case plan.Statements >= AutoStatementThreshold:
		plan.Engine, plan.Reason = "bytecode", "statement_threshold"
	}
	if err = executionErr(ctx); err != nil {
		return EnginePlan{}, err
	}
	return plan, nil
}

// RunAutoContext plans once, executes exactly once, and never retries a failed
// run in another engine. Optional host-owned cache is used only for bytecode;
// each invocation still checks authorization, limits and its own deadline.
func RunAutoContext(ctx context.Context, src string, limits Limits, policy Permissions, cache *Cache) (Result, error) {
	plan, err := PlanEngine(ctx, src, limits, policy)
	if err != nil {
		return Result{}, err
	}
	if plan.Engine == "reference" {
		return RunContext(ctx, src, limits)
	}
	if cache != nil {
		return cache.RunContext(ctx, src, limits)
	}
	return RunBytecodeContext(ctx, src, limits)
}
