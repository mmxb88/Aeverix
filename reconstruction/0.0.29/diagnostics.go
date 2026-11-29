package core

import (
	"errors"
	"fmt"
	"unicode/utf8"
)

// Diagnostic positions are one-based scanner line and character column.
// A zero position means unavailable, never an invented location.
type Diagnostic struct {
	Code    string         `json:"code"`
	Message string         `json:"message"`
	Line    int            `json:"line"`
	Column  int            `json:"column"`
	Fix     *SuggestedEdit `json:"fix,omitempty"`
}

// SuggestedEdit uses zero-based UTF-8 byte offsets, [start,end). A fix is
// returned only after the ordinary static checker accepts the edited source.
// It is not automatically applied and does not authorize or execute anything.
type SuggestedEdit struct {
	Start       int      `json:"start"`
	End         int      `json:"end"`
	Replacement string   `json:"replacement"`
	Verified    bool     `json:"verified"`
	Analysis    Analysis `json:"analysis"`
}

type DiagnosticReport struct {
	Schema      string       `json:"schema"`
	Status      string       `json:"status"`
	Analysis    *Analysis    `json:"analysis,omitempty"`
	Diagnostics []Diagnostic `json:"diagnostics"`
}

type locatedError struct {
	err       error
	code      string
	pos       sourcePosition
	insertion *int
}

func (e *locatedError) Error() string { return e.err.Error() }
func (e *locatedError) Unwrap() error { return e.err }
func locate(err error, code string, pos sourcePosition) error {
	var existing *locatedError
	if errors.As(err, &existing) {
		return err
	}
	return &locatedError{err: err, code: code, pos: pos}
}
func (c *staticChecker) located(err error, pos sourcePosition) error {
	if c.positions == nil {
		return err
	}
	return locate(err, "static_error", pos)
}
func statementKeyword(s string) bool {
	switch s {
	case "let", "emit", "assert", "return", "if", "repeat", "fn", "else":
		return true
	}
	return false
}
func (r *reader) missingSemicolon(offset int) error {
	return &locatedError{err: fmt.Errorf("expected semicolon"), code: "missing_semicolon", pos: sourcePosition{r.s.Position.Line, r.s.Position.Column}, insertion: &offset}
}
func positionAt(src string, offset int) sourcePosition {
	p := sourcePosition{1, 1}
	for i, r := range src[:offset] {
		if i == 0 && r == '\uFEFF' {
			continue
		}
		if r == '\n' {
			p.Line++
			p.Column = 1
		} else {
			p.Column++
		}
	}
	return p
}

// Diagnose performs static analysis only. The original checker is authoritative;
// diagnostic parsing runs only after it rejects the source. At most one edit
// is proposed and one edited program is checked. Runtime success is not proven.
func Diagnose(src string) DiagnosticReport {
	r := DiagnosticReport{Schema: "aevrix.diagnostic.v1", Status: "error", Diagnostics: []Diagnostic{}}
	fail := func(d Diagnostic) DiagnosticReport { r.Diagnostics = append(r.Diagnostics, d); return r }
	if len(src) > MaxBytes {
		return fail(Diagnostic{Code: "source_limit", Message: "source exceeds byte limit"})
	}
	if !utf8.ValidString(src) {
		return fail(Diagnostic{Code: "invalid_utf8", Message: "source is not valid UTF-8"})
	}
	analysis, err := Check(src)
	if err == nil {
		r.Status = "ok"
		r.Analysis = &analysis
		return r
	}
	_, detail := checkMode(src, true)
	d := Diagnostic{Code: "static_error", Message: "source rejected by static checker"}
	var le *locatedError
	if errors.As(detail, &le) {
		d.Code, d.Line, d.Column = le.code, le.pos.Line, le.pos.Column
		// Error messages may contain source identifiers; bound them and retain UTF-8.
		msg := le.Error()
		if len(msg) > 256 {
			msg = msg[:256]
			for !utf8.ValidString(msg) {
				msg = msg[:len(msg)-1]
			}
		}
		d.Message = msg
		if le.insertion != nil {
			i := *le.insertion
			if i >= 0 && i <= len(src) && len(src) < MaxBytes && (i == len(src) || utf8.RuneStart(src[i])) {
				pos := positionAt(src, i)
				d.Line, d.Column = pos.Line, pos.Column
				if verified, e := Check(src[:i] + ";" + src[i:]); e == nil {
					d.Fix = &SuggestedEdit{Start: i, End: i, Replacement: ";", Verified: true, Analysis: verified}
				}
			}
		}
	}
	return fail(d)
}
