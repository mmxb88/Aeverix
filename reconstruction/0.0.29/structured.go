package core

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"strconv"
	"unicode/utf8"
)

// Value preserves AEVRIX types without rounding int64 in JSON consumers.
// Integer payloads are decimal strings; lists contain decimal strings.
// Invalid UTF-8 string bytes use base64, retaining the language string type.
// Exactly one payload is present for each emitted value.
type Value struct {
	Type         string    `json:"type"`
	Int          *string   `json:"int,omitempty"`
	Bool         *bool     `json:"bool,omitempty"`
	String       *string   `json:"string,omitempty"`
	StringBase64 *string   `json:"string_base64,omitempty"`
	Ints         *[]string `json:"ints,omitempty"`
}

// StructuredReport contains results only after successful execution.
// A non-nil pointer to an empty slice encodes [] for a successful empty run.
type StructuredReport struct {
	Schema string   `json:"schema"`
	Status string   `json:"status"`
	Steps  int      `json:"steps"`
	Values *[]Value `json:"values,omitempty"`
	Error  string   `json:"error,omitempty"`
}

type valueCollector struct{ values []Value }

func (c *valueCollector) add(v any) error {
	if len(c.values) >= MaxSteps {
		return fmt.Errorf("structured result limit")
	}
	var item Value
	switch x := v.(type) {
	case int64:
		s := strconv.FormatInt(x, 10)
		item = Value{Type: "int", Int: &s}
	case bool:
		item = Value{Type: "bool", Bool: &x}
	case string:
		item.Type = "string"
		if utf8.ValidString(x) {
			item.String = &x
		} else {
			s := base64.StdEncoding.EncodeToString([]byte(x))
			item.StringBase64 = &s
		}
	case intList:
		xs := make([]string, len(x))
		for i, n := range x {
			xs[i] = strconv.FormatInt(n, 10)
		}
		item = Value{Type: "ints", Ints: &xs}
	default:
		return fmt.Errorf("unsupported structured result type")
	}
	c.values = append(c.values, item)
	return nil
}

// RunStructuredContext executes once with host permissions. Legacy text byte
// limits and logical fuel are unchanged; collection is per execution and only
// occurs after a successful emit budget check. No partial values escape on error.
// Direct Go reference and VM only. No external bytecode or host calls.
func RunStructuredContext(ctx context.Context, src string, limits Limits, policy Permissions, engine string) (StructuredReport, error) {
	report := StructuredReport{Schema: "aevrix.result.v1", Status: "error"}
	fail := func(code string, err error) (StructuredReport, error) {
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
		return fail("invalid_engine", fmt.Errorf("unsupported structured engine"))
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
	c := &valueCollector{values: make([]Value, 0)}
	var result Result
	var err error
	if engine == "reference" {
		result, err = runReferenceCollected(ctx, src, limits, nil, c)
	} else {
		var p *Program
		p, err = Compile(src)
		if err == nil {
			result, err = p.executeCollected(ctx, limits, nil, c)
		}
	}
	if err != nil {
		return fail("execution_failed", err)
	}
	if err = executionErr(ctx); err != nil {
		return fail("execution_failed", err)
	}
	report.Status, report.Steps, report.Values = "ok", result.Steps, &c.values
	return report, nil
}
