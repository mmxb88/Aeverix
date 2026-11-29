package core

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"go/ast"
	"unicode/utf8"
)

type sourcePosition struct{ Line, Column int }

// TraceEvent describes a consumed logical fuel unit, not a machine opcode.
// Positions are one-based scanner columns, including Unicode code points.
// Expressions use the first token; synthetic returns use the expression start.
type TraceEvent struct {
	Step        int    `json:"step"`
	Instruction string `json:"instruction"`
	Line        int    `json:"line"`
	Column      int    `json:"column"`
}

// TraceReport deliberately excludes source text and variable values from events.
// Output is present only after successful, authorized execution. On failure,
// Steps and Events are diagnostic metadata, not a partial language result.
type TraceReport struct {
	Schema       string       `json:"schema"`
	Status       string       `json:"status"`
	Steps        int          `json:"steps"`
	Events       []TraceEvent `json:"events"`
	Output       *string      `json:"output,omitempty"`
	OutputBase64 *string      `json:"output_base64,omitempty"`
	Error        string       `json:"error,omitempty"`
}

type traceRecorder struct {
	positions map[ast.Expr]sourcePosition
	events    []TraceEvent
}

func (t *traceRecorder) record(kind string, pos sourcePosition) {
	t.events = append(t.events, TraceEvent{len(t.events) + 1, kind, pos.Line, pos.Column})
}

func expressionKind(x ast.Expr) string {
	switch x.(type) {
	case *ast.CallExpr:
		return "call"
	case *ast.ParenExpr:
		return "paren"
	case *ast.Ident:
		return "identifier"
	case *ast.BasicLit:
		return "literal"
	case *ast.UnaryExpr:
		return "unary"
	case *ast.BinaryExpr:
		return "binary"
	default:
		return "expression"
	}
}

// RunTraceContext collects per-execution logical events in the direct reference
// or bytecode engine. At most MaxSteps events are retained. No shared recorder,
// no timestamp, no host calls and no additional fuel consumption.
// The final event is the last consumed fuel unit, not an exact fault position.
// Cancellation timing is inherently nondeterministic. The returned error is
// for trusted hosts; the JSON report exposes only a coarse stable error code.
func RunTraceContext(ctx context.Context, src string, limits Limits, policy Permissions, engine string) (TraceReport, error) {
	report := TraceReport{Schema: "aevrix.trace.v1", Status: "error", Events: []TraceEvent{}}
	fail := func(code string, err error) (TraceReport, error) {
		if errors.Is(err, context.Canceled) {
			code = "canceled"
		}
		if errors.Is(err, context.DeadlineExceeded) {
			code = "deadline_exceeded"
		}
		report.Error = code
		return report, err
	}
	if err := executionErr(ctx); err != nil {
		return fail("invalid_context", err)
	}
	if engine != "reference" && engine != "bytecode" && engine != "auto" {
		return fail("invalid_engine", fmt.Errorf("unsupported trace engine"))
	}
	if err := limits.Validate(); err != nil {
		return fail("invalid_limits", err)
	}
	var authErr error
	if engine == "auto" {
		var plan EnginePlan
		plan, authErr = PlanEngine(ctx, src, limits, policy)
		if authErr == nil {
			engine = plan.Engine
		}
	} else {
		authErr = Authorize(src, policy)
	}
	if err := authErr; err != nil {
		if errors.Is(err, ErrPermission) {
			return fail("permission_denied", err)
		}
		return fail("invalid_source", err)
	}
	trace := &traceRecorder{positions: make(map[ast.Expr]sourcePosition), events: make([]TraceEvent, 0)}
	var r Result
	var err error
	if engine == "reference" {
		r, err = runReference(ctx, src, limits, trace)
	} else {
		var p *Program
		p, err = compileWithPositions(src, trace.positions)
		if err == nil {
			r, err = p.executeContext(ctx, limits, trace)
		}
	}
	report.Events, report.Steps = trace.events, len(trace.events)
	if err != nil {
		return fail("execution_failed", err)
	}
	if err = executionErr(ctx); err != nil {
		return fail("execution_failed", err)
	}
	if r.Steps != report.Steps {
		return fail("trace_invariant", fmt.Errorf("trace count mismatch"))
	}
	report.Status = "ok"
	if utf8.ValidString(r.Output) {
		report.Output = &r.Output
	} else {
		encoded := base64.StdEncoding.EncodeToString([]byte(r.Output))
		report.OutputBase64 = &encoded
	}
	return report, nil
}
