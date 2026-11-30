// Package core is a new, bounded reference interpreter, not the original AEVRIX VM.
package core

import (
	"context"
	"fmt"
	"go/ast"
	"go/parser"
	goscanner "go/scanner"
	"go/token"
	"math/big"
	"strconv"
	"strings"
	"text/scanner"
)

const MaxBytes = 65536
const MaxSteps = 10000
const MaxRepeat = 10000
const MaxCallDepth = 32
const MaxParameters = 16

type Result struct {
	Output string
	Steps  int
}
type stmt struct {
	kind, name string
	expr       ast.Expr
	yes, no    []stmt
	fn         *function
	pos        sourcePosition
}
type reader struct {
	s          scanner.Scanner
	tok        rune
	text       string
	err        error
	inFunction bool
	positions  map[ast.Expr]sourcePosition
	diagnostic bool
	objectExpressions bool
}

func (r *reader) next() { r.tok = r.s.Scan(); r.text = r.s.TokenText() }
func (r *reader) want(t rune) error {
	if r.tok != t {
		return fmt.Errorf("expected %q at %s", t, r.s.Position)
	}
	r.next()
	return nil
}
func (r *reader) expression(end rune) (ast.Expr, error) {
	var parts []string
	var offsets map[token.Pos]sourcePosition
	if r.positions != nil { offsets = make(map[token.Pos]sourcePosition) }
	offset := token.Pos(1)
	depth, objectDepth := 0, 0
	lastEnd := 0
	for r.tok != scanner.EOF {
		if r.tok == end && depth == 0 && objectDepth == 0 {
			break
		}
		if r.diagnostic && end == ';' && depth == 0 && objectDepth == 0 && len(parts) > 0 && (r.tok == '}' || statementKeyword(r.text)) {
			if _, err := parser.ParseExpr(strings.Join(parts, " ")); err == nil {
				return nil, r.missingSemicolon(lastEnd)
			}
		}
		if r.diagnostic { lastEnd = r.s.Position.Offset + len(r.text) }
		part := r.text
		switch r.tok {
		case '(':
			depth++
		case ')':
			depth--
		case '{':
			if !r.objectExpressions {
				return nil, fmt.Errorf("unexpected token in expression")
			}
			if objectDepth >= maxObjectDepth {
				return nil, fmt.Errorf("object nesting limit")
			}
			objectDepth++
			// The Go AST is only a syntax carrier, never a Go value or type.
			part = "struct{}{"
		case '}':
			if !r.objectExpressions || objectDepth == 0 {
				return nil, fmt.Errorf("unexpected token in expression")
			}
			objectDepth--
		case ';':
			return nil, fmt.Errorf("unexpected token in expression")
		}
		if depth < 0 || depth > 64 || len(parts) >= 1024 {
			return nil, fmt.Errorf("expression limit")
		}
		// Keep compound operators adjacent, without merging identifiers.
		if (r.text == "=" || r.text == "&" || r.text == "|") && len(parts) > 0 {
			p := parts[len(parts)-1]
			if strings.Contains("= ! < > & |", p) && len(p) == 1 {
				parts[len(parts)-1] += r.text
				if offsets != nil { offset += token.Pos(len(r.text)) }
				r.next()
				continue
			}
		}
		if offsets != nil {
			offsets[offset] = sourcePosition{r.s.Position.Line, r.s.Position.Column}
			offset += token.Pos(len(part)+1)
		}
		parts = append(parts, part)
		r.next()
	}
	if r.diagnostic && end == ';' && r.tok == scanner.EOF && depth == 0 && objectDepth == 0 && len(parts) > 0 {
		if _, err := parser.ParseExpr(strings.Join(parts, " ")); err == nil {
			return nil, r.missingSemicolon(lastEnd)
		}
	}
	if depth != 0 || objectDepth != 0 || len(parts) == 0 || r.tok != end {
		return nil, fmt.Errorf("incomplete expression")
	}
	x, e := parser.ParseExpr(strings.Join(parts, " "))
	if e != nil {
		if r.diagnostic {
			pos := sourcePosition{r.s.Position.Line, r.s.Position.Column}
			if list, ok := e.(goscanner.ErrorList); ok && len(list) > 0 {
				if mapped, ok := offsets[token.Pos(list[0].Pos.Offset+1)]; ok { pos = mapped }
				e = fmt.Errorf("%s", list[0].Msg)
			}
			return nil, locate(e, "syntax_error", pos)
		}
		return nil, e
	}
	if r.objectExpressions {
		if err := validateNativeObjectSyntax(x); err != nil {
			return nil, err
		}
	}
	if offsets != nil {
		ast.Inspect(x, func(n ast.Node) bool {
			if e, ok := n.(ast.Expr); ok { r.positions[e] = offsets[e.Pos()] }
			return true
		})
	}
	return x, nil
}
func (r *reader) block(depth int, stop rune) ([]stmt, error) {
	if depth > 64 {
		return nil, fmt.Errorf("nesting limit")
	}
	var out []stmt
	for r.tok != stop {
		if r.tok == scanner.EOF || len(out) >= MaxSteps {
			return nil, fmt.Errorf("statement limit or incomplete block")
		}
		s := stmt{kind: r.text, pos: sourcePosition{r.s.Position.Line, r.s.Position.Column}}
		r.next()
		switch s.kind {
		case "let":
			if r.tok != scanner.Ident {
				return nil, fmt.Errorf("expected name")
			}
			s.name = r.text
			r.next()
			if e := r.want('='); e != nil {
				return nil, e
			}
			fallthrough
		case "emit", "return", "assert":
			if s.kind == "return" && !r.inFunction {
				return nil, fmt.Errorf("return outside function")
			}
			x, e := r.expression(';')
			if e != nil {
				return nil, e
			}
			s.expr = x
			r.next()
		case "fn":
			if depth != 0 || r.inFunction {
				return nil, fmt.Errorf("function must be top-level")
			}
			f, e := r.function()
			if e != nil {
				return nil, e
			}
			s.fn = f
		case "if", "repeat":
			x, e := r.expression('{')
			if e != nil {
				return nil, e
			}
			s.expr = x
			r.next()
			s.yes, e = r.block(depth+1, '}')
			if e != nil {
				return nil, e
			}
			r.next()
			if s.kind == "if" && r.text == "else" {
				r.next()
				if e = r.want('{'); e != nil {
					return nil, e
				}
				s.no, e = r.block(depth+1, '}')
				if e != nil {
					return nil, e
				}
				r.next()
			}
		default:
			return nil, fmt.Errorf("unsupported statement %q", s.kind)
		}
		out = append(out, s)
	}
	return out, nil
}
func parse(src string) ([]stmt, error) { return parseWithPositions(src, nil) }

func parseWithPositions(src string, positions map[ast.Expr]sourcePosition) ([]stmt, error) {
	return parseMode(src, positions, false)
}

func parseMode(src string, positions map[ast.Expr]sourcePosition, diagnostic bool) ([]stmt, error) {
	return parseProgramMode(src, positions, diagnostic, false)
}

func parseProgramMode(src string, positions map[ast.Expr]sourcePosition, diagnostic, objectExpressions bool) ([]stmt, error) {
	if len(src) > MaxBytes { return nil, fmt.Errorf("source limit") }
	r := &reader{positions: positions, diagnostic: diagnostic, objectExpressions: objectExpressions}
	r.s.Init(strings.NewReader(src))
	r.s.Mode = scanner.ScanIdents | scanner.ScanInts | scanner.ScanStrings | scanner.ScanComments | scanner.SkipComments
	r.s.Error = func(s *scanner.Scanner, m string) {
		if diagnostic && r.err != nil { return }
		r.err = fmt.Errorf("scan: %s", m)
		if diagnostic { r.err = locate(r.err, "scan_error", sourcePosition{s.Position.Line, s.Position.Column}) }
	}
	r.next()
	p, e := r.block(0, scanner.EOF)
	if r.err != nil {
		return nil, r.err
	}
	if diagnostic && e != nil { e = locate(e, "syntax_error", sourcePosition{r.s.Position.Line, r.s.Position.Column}) }
	return p, e
}

type machine struct {
	ctx          context.Context
	left, used   int
	out          strings.Builder
	functions    map[string]*function
	calls        int
	listElements int
	limits       Limits
	trace        *traceRecorder
	values       *valueCollector
	objectBudget *nativeObjectBudget // non-nil only in private object execution
}

func (m *machine) tick(kind string, pos sourcePosition) error {
	if err := executionErr(m.ctx); err != nil {
		return err
	}
	if m.left == 0 {
		return fmt.Errorf("instruction budget exhausted")
	}
	m.left--
	m.used++
	if m.trace != nil { m.trace.record(kind, pos) }
	return nil
}
func (m *machine) eval(x ast.Expr, env map[string]any, depth int) (any, error) {
	if depth > 64 {
		return nil, fmt.Errorf("expression nesting limit")
	}
	var kind string
	var pos sourcePosition
	if m.trace != nil { kind, pos = expressionKind(x), m.trace.positions[x] }
	if e := m.tick(kind, pos); e != nil {
		return nil, e
	}
	bad := func() (any, error) { return nil, fmt.Errorf("unsupported expression or type") }
	switch v := x.(type) {
	case *ast.CompositeLit:
		if m.objectBudget == nil {
			return bad()
		}
		return m.evalNativeObject(v, env, depth)
	case *ast.SelectorExpr:
		if m.objectBudget == nil {
			return bad()
		}
		return m.evalNativeSelector(v, env, depth)
	case *ast.CallExpr:
		return m.call(v, env, depth)
	case *ast.ParenExpr:
		return m.eval(v.X, env, depth+1)
	case *ast.Ident:
		if v.Name == "true" {
			return true, nil
		}
		if v.Name == "false" {
			return false, nil
		}
		a, ok := env[v.Name]
		if ok {
			return a, nil
		}
		return nil, fmt.Errorf("undefined %s", v.Name)
	case *ast.BasicLit:
		switch v.Kind {
		case token.INT:
			return strconv.ParseInt(v.Value, 10, 64)
		case token.STRING:
			return strconv.Unquote(v.Value)
		}
	case *ast.UnaryExpr:
		a, e := m.eval(v.X, env, depth+1)
		if e != nil {
			return nil, e
		}
		if v.Op == token.NOT {
			if b, ok := a.(bool); ok {
				return !b, nil
			}
		}
		if v.Op == token.SUB {
			if b, ok := a.(int64); ok && b != (-1<<63) {
				return -b, nil
			}
		}
		return bad()
	case *ast.BinaryExpr:
		a, e := m.eval(v.X, env, depth+1)
		if e != nil {
			return nil, e
		}
		if v.Op == token.LAND || v.Op == token.LOR {
			b, ok := a.(bool)
			if !ok {
				return bad()
			}
			if (v.Op == token.LAND && !b) || (v.Op == token.LOR && b) {
				return b, nil
			}
			c, e := m.eval(v.Y, env, depth+1)
			if e != nil {
				return nil, e
			}
			if q, ok := c.(bool); ok {
				return q, nil
			}
			return bad()
		}
		b, e := m.eval(v.Y, env, depth+1)
		if e != nil {
			return nil, e
		}
		return binary(v.Op, a, b)
	}
	return bad()
}
func binary(op token.Token, a, b any) (any, error) {
	bad := func() (any, error) { return nil, fmt.Errorf("unsupported expression or type") }
	if isList(a) || isList(b) {
		return bad()
	}
	if op == token.EQL {
		return a == b, nil
	}
	if op == token.NEQ {
		return a != b, nil
	}
	i, ok := a.(int64)
	j, ok2 := b.(int64)
	if !ok || !ok2 {
		return bad()
	}
	z := big.NewInt(i)
	w := big.NewInt(j)
	switch op {
	case token.LSS:
		return i < j, nil
	case token.LEQ:
		return i <= j, nil
	case token.GTR:
		return i > j, nil
	case token.GEQ:
		return i >= j, nil
	case token.ADD:
		z.Add(z, w)
	case token.SUB:
		z.Sub(z, w)
	case token.MUL:
		z.Mul(z, w)
	case token.QUO, token.REM:
		if j == 0 {
			return nil, fmt.Errorf("division by zero")
		}
		if op == token.QUO {
			z.Quo(z, w)
		} else {
			z.Rem(z, w)
		}
	default:
		return bad()
	}
	if !z.IsInt64() {
		return nil, fmt.Errorf("integer overflow")
	}
	return z.Int64(), nil
}
func (m *machine) run(p []stmt, env map[string]any) (any, bool, error) {
	for _, s := range p {
		if e := m.tick(s.kind, s.pos); e != nil {
			return nil, false, e
		}
		if s.kind == "fn" {
			continue
		}
		v, e := m.eval(s.expr, env, 0)
		if e != nil {
			return nil, false, e
		}
		switch s.kind {
		case "let":
			if reserved(s.name) || m.functions[s.name] != nil {
				return nil, false, fmt.Errorf("reserved name")
			}
			if _, ok := env[s.name]; ok {
				return nil, false, fmt.Errorf("duplicate name")
			}
			env[s.name] = v
		case "return":
			return v, true, nil
		case "emit":
			line := fmt.Sprintln(v)
			if m.out.Len()+len(line) > m.limits.OutputBytes {
				return nil, false, fmt.Errorf("output limit")
			}
			m.out.WriteString(line)
			if m.values != nil {
				if err := m.values.add(v); err != nil { return nil, false, err }
			}
		case "assert":
			b, ok := v.(bool)
			if !ok {
				return nil, false, fmt.Errorf("assert needs boolean")
			}
			if !b {
				return nil, false, fmt.Errorf("assertion failed")
			}
		case "repeat":
			n, err := repeatCount(v)
			if err != nil {
				return nil, false, err
			}
			for j := 0; j < n; j++ {
				if err := m.tick("repeat_iteration", s.pos); err != nil {
					return nil, false, err
				}
				local := make(map[string]any, len(env))
				for k, v := range env {
					local[k] = v
				}
				if value, returned, err := m.run(s.yes, local); err != nil || returned {
					return value, returned, err
				}
			}
		case "if":
			b, ok := v.(bool)
			if !ok {
				return nil, false, fmt.Errorf("if needs boolean")
			}
			branch := s.no
			if b {
				branch = s.yes
			}
			local := make(map[string]any, len(env))
			for k, v := range env {
				local[k] = v
			}
			if value, returned, err := m.run(branch, local); err != nil || returned {
				return value, returned, err
			}
		}
	}
	return nil, false, nil
}

// Run interprets the supported subset without host calls. Failed runs return no output.
func Run(src string, budget int) (Result, error) {
	return RunWithLimits(src, DefaultLimits(budget))
}

func RunWithLimits(src string, limits Limits) (Result, error) {
	return RunContext(context.Background(), src, limits)
}

// RunContext cooperatively cancels at logical instruction boundaries.
func RunContext(ctx context.Context, src string, limits Limits) (Result, error) {
	return runReference(ctx, src, limits, nil)
}

func runReference(ctx context.Context, src string, limits Limits, trace *traceRecorder) (Result, error) {
	return runReferenceCollected(ctx, src, limits, trace, nil)
}

func runReferenceCollected(ctx context.Context, src string, limits Limits, trace *traceRecorder, values *valueCollector) (Result, error) {
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	if e := limits.Validate(); e != nil {
		return Result{}, e
	}
	var positions map[ast.Expr]sourcePosition
	if trace != nil { positions = trace.positions }
	p, e := parseWithPositions(src, positions)
	if e != nil {
		return Result{}, e
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	m := &machine{ctx: ctx, left: limits.Fuel, limits: limits, functions: map[string]*function{}, trace: trace, values: values}
	for _, s := range p {
		if s.fn != nil {
			if m.functions[s.fn.name] != nil {
				return Result{}, fmt.Errorf("duplicate function")
			}
			m.functions[s.fn.name] = s.fn
		}
	}
	if _, _, e = m.run(p, map[string]any{}); e != nil {
		return Result{}, e
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	return Result{m.out.String(), m.used}, nil
}
