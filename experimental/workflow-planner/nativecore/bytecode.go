package core

import (
	"context"
	"fmt"
	"go/ast"
	"go/token"
	"strconv"
	"strings"
)

// Internal bytecode: no public loader and no arbitrary jump targets from users.
type opcode uint8

const (
	opTick opcode = iota
	opPush
	opLoad
	opUnary
	opBinary
	opLogical
	opBool
	opJump
	opBranch
	opScope
	opUnscope
	opLet
	opEmit
	opReturn
	opCallBegin
	opArg
	opInvoke
	opTrap
	opAssert
	opBuiltinArg
	opBuiltin
	opRepeatBegin
	opRepeatNext
	// Private object opcodes are appended to preserve legacy backend numbers.
	opNativeObject
	opNativeSelector
	opNativeObjectQuery
	opNativeCollection
)

type instruction struct {
	op    opcode
	n     int
	name  string
	value any
	tok   token.Token
}
type byteFunction struct {
	params []parameter
	result string
	code   []instruction
}

// Program is an immutable compiled program. The zero value is invalid.
type Program struct {
	main  []instruction
	funcs map[string]byteFunction
}

const MaxBytecode = 131072
const MaxStack = 1024

type compiler struct {
	code  []instruction
	total *int
	err   error
	positions map[ast.Expr]sourcePosition
	objectExpressions bool
	objectQueryFunctions map[string]byteFunction // local functions take precedence
}

func (c *compiler) add(i instruction) int {
	if c.err != nil {
		return -1
	}
	if *c.total >= MaxBytecode {
		c.err = fmt.Errorf("bytecode limit")
		return -1
	}
	*c.total++
	c.code = append(c.code, i)
	return len(c.code) - 1
}
func (c *compiler) patch(i int) {
	if i >= 0 {
		c.code[i].n = len(c.code)
	}
}
func (c *compiler) trap(msg string) { c.add(instruction{op: opTrap, name: msg}) }
// Trace-only compilation uses otherwise unused opTick operands for metadata.
// Normal bytecode and the C99 image remain unchanged.
func (c *compiler) tick(kind string, pos sourcePosition) {
	i := instruction{op: opTick}
	if c.positions != nil { i.name, i.n, i.value = kind, pos.Line, pos.Column }
	c.add(i)
}

func (c *compiler) expr(x ast.Expr, d int) {
	if c.err != nil {
		return
	}
	if d > 64 {
		c.trap("expression nesting limit")
		return
	}
	if c.positions != nil { c.tick(expressionKind(x), c.positions[x]) } else { c.tick("", sourcePosition{}) }
	switch v := x.(type) {
	case *ast.CompositeLit:
		if !c.objectExpressions {
			c.trap("unsupported expression or type")
			return
		}
		c.nativeObject(v, d)
	case *ast.SelectorExpr:
		if !c.objectExpressions {
			c.trap("unsupported expression or type")
			return
		}
		c.expr(v.X, d+1)
		c.add(instruction{op: opNativeSelector, name: v.Sel.Name})
	case *ast.ParenExpr:
		c.expr(v.X, d+1)
	case *ast.Ident:
		c.add(instruction{op: opLoad, name: v.Name})
	case *ast.BasicLit:
		var a any
		var e error
		switch v.Kind {
		case token.INT:
			a, e = strconv.ParseInt(v.Value, 10, 64)
		case token.STRING:
			a, e = strconv.Unquote(v.Value)
		default:
			c.trap("unsupported expression or type")
			return
		}
		if e != nil {
			c.trap(e.Error())
			return
		}
		c.add(instruction{op: opPush, value: a})
	case *ast.UnaryExpr:
		c.expr(v.X, d+1)
		c.add(instruction{op: opUnary, tok: v.Op})
	case *ast.BinaryExpr:
		c.expr(v.X, d+1)
		if v.Op == token.LAND || v.Op == token.LOR {
			j := c.add(instruction{op: opLogical, tok: v.Op})
			c.expr(v.Y, d+1)
			c.add(instruction{op: opBool})
			c.patch(j)
		} else {
			c.expr(v.Y, d+1)
			c.add(instruction{op: opBinary, tok: v.Op})
		}
	case *ast.CallExpr:
		id, ok := v.Fun.(*ast.Ident)
		if !ok || v.Ellipsis.IsValid() {
			c.trap("only named local functions supported")
			return
		}
		if c.objectExpressions && nativeCollectionCall(id.Name) {
			if _, local := c.objectQueryFunctions[id.Name]; !local {
				c.compileCollection(id.Name, v.Args, d)
				return
			}
		}
		if c.objectExpressions && nativeObjectQueryArity(id.Name) != 0 {
			if _, local := c.objectQueryFunctions[id.Name]; !local {
				c.nativeObjectQuery(id.Name, v.Args, d)
				return
			}
		}
		if builtinArity(id.Name) != 0 {
			if !validBuiltinArity(id.Name, len(v.Args)) {
				c.trap("argument count mismatch")
				return
			}
			if id.Name == "choose" {
				c.expr(v.Args[0], d+1)
				j := c.add(instruction{op: opBranch, name: "choose"})
				c.expr(v.Args[1], d+1)
				k := c.add(instruction{op: opJump})
				c.patch(j)
				c.expr(v.Args[2], d+1)
				c.patch(k)
				return
			}
			for i, a := range v.Args {
				c.expr(a, d+1)
				c.add(instruction{op: opBuiltinArg, name: id.Name, n: i})
			}
			i := instruction{op: opBuiltin, name: id.Name, n: len(v.Args)}
			if c.positions != nil { i.value = c.positions[x] }
			c.add(i)
			return
		}
		c.add(instruction{op: opCallBegin, name: id.Name, n: len(v.Args)})
		for i, a := range v.Args {
			c.expr(a, d+1)
			c.add(instruction{op: opArg, name: id.Name, n: i})
		}
		c.add(instruction{op: opInvoke, name: id.Name, n: len(v.Args)})
	default:
		c.trap("unsupported expression or type")
	}
}
func (c *compiler) block(p []stmt) {
	for _, s := range p {
		if c.err != nil {
			return
		}
		c.tick(s.kind, s.pos)
		if s.kind == "fn" {
			continue
		}
		c.expr(s.expr, 0)
		switch s.kind {
		case "let":
			c.add(instruction{op: opLet, name: s.name})
		case "emit":
			c.add(instruction{op: opEmit})
		case "assert":
			c.add(instruction{op: opAssert})
		case "return":
			c.add(instruction{op: opReturn})
		case "repeat":
			j := c.add(instruction{op: opRepeatBegin})
			start := len(c.code)
			c.tick("repeat_iteration", s.pos)
			c.add(instruction{op: opScope})
			c.block(s.yes)
			c.add(instruction{op: opUnscope})
			c.add(instruction{op: opRepeatNext, n: start})
			c.patch(j)
		case "if":
			j := c.add(instruction{op: opBranch})
			c.add(instruction{op: opScope})
			c.block(s.yes)
			c.add(instruction{op: opUnscope})
			k := c.add(instruction{op: opJump})
			c.patch(j)
			c.add(instruction{op: opScope})
			c.block(s.no)
			c.add(instruction{op: opUnscope})
			c.patch(k)
		}
	}
}

// Compile lowers the supported syntax to bounded internal bytecode. Errors in
// unreachable ordinary expressions are deferred, preserving reference runtime
// semantics. Unbound private native operations are rejected before lowering.
func Compile(src string) (*Program, error) { return compileWithPositions(src, nil) }

func compileWithPositions(src string, positions map[ast.Expr]sourcePosition) (*Program, error) {
	p, e := parseWithPositions(src, positions)
	if e != nil {
		return nil, e
	}
	return compileStatements(p, positions, false)
}

func compileStatements(p []stmt, positions map[ast.Expr]sourcePosition, objects bool) (*Program, error) {
	if !objects {
		if err := rejectPublicNativeCalls(p); err != nil {
			return nil, err
		}
	}
	b := &Program{funcs: map[string]byteFunction{}}
	total := 0
	var queryFunctions map[string]byteFunction
	if objects {
		queryFunctions = make(map[string]byteFunction)
		for _, s := range p {
			if s.fn != nil {
				queryFunctions[s.fn.name] = byteFunction{}
			}
		}
	}
	for _, s := range p {
		if s.fn == nil {
			continue
		}
		f := s.fn
		if _, ok := b.funcs[f.name]; ok {
			return nil, fmt.Errorf("duplicate function")
		}
		c := compiler{total: &total, positions: positions, objectExpressions: objects, objectQueryFunctions: queryFunctions}
		c.block(f.body)
		if c.err != nil {
			return nil, c.err
		}
		b.funcs[f.name] = byteFunction{f.params, f.result, c.code}
	}
	c := compiler{total: &total, positions: positions, objectExpressions: objects, objectQueryFunctions: queryFunctions}
	c.block(p)
	if c.err != nil {
		return nil, c.err
	}
	b.main = c.code
	return b, nil
}

type vm struct {
	ctx               context.Context
	p                 *Program
	left, used, calls int
	listElements      int
	limits            Limits
	out               strings.Builder
	trace             *traceRecorder
	values            *valueCollector
	objectBudget      *nativeObjectBudget // private object runs only
}

func (v *vm) exec(code []instruction, env map[string]any) (any, bool, error) {
	stack := make([]any, 0, 16)
	scopes := []map[string]any{}
	var loops [64]int
	nl := 0
	bad := func() (any, bool, error) { return nil, false, fmt.Errorf("invalid bytecode state") }
	fail := func(msg string) (any, bool, error) { return nil, false, fmt.Errorf("%s", msg) }
	for pc := 0; pc < len(code); pc++ {
		i := code[pc]
		if len(stack) > MaxStack {
			return fail("operand stack limit")
		}
		switch i.op {
		case opTick:
			if err := executionErr(v.ctx); err != nil {
				return nil, false, err
			}
			if v.left == 0 {
				return fail("instruction budget exhausted")
			}
			v.left--
			v.used++
			if v.trace != nil {
				column, _ := i.value.(int)
				v.trace.record(i.name, sourcePosition{i.n, column})
			}
		case opPush:
			stack = append(stack, i.value)
		case opLoad:
			var a any
			var ok bool
			switch i.name {
			case "true":
				a, ok = true, true
			case "false":
				a, ok = false, true
			default:
				a, ok = env[i.name]
			}
			if !ok {
				return fail("undefined " + i.name)
			}
			stack = append(stack, a)
		case opUnary:
			if len(stack) < 1 {
				return bad()
			}
			a := stack[len(stack)-1]
			switch i.tok {
			case token.NOT:
				if x, ok := a.(bool); ok {
					stack[len(stack)-1] = !x
					continue
				}
			case token.SUB:
				if x, ok := a.(int64); ok && x != (-1<<63) {
					stack[len(stack)-1] = -x
					continue
				}
			}
			return fail("unsupported expression or type")
		case opBinary:
			if len(stack) < 2 {
				return bad()
			}
			n := len(stack) - 2
			a, e := fastBinary(i.tok, stack[n], stack[n+1])
			if e != nil {
				return nil, false, e
			}
			stack[n+1] = nil
			stack = stack[:n+1]
			stack[n] = a
		case opLogical:
			if len(stack) < 1 {
				return bad()
			}
			n := len(stack) - 1
			b, ok := stack[n].(bool)
			if !ok {
				return fail("unsupported expression or type")
			}
			if (i.tok == token.LAND && !b) || (i.tok == token.LOR && b) {
				pc = i.n - 1
			} else {
				stack[n] = nil
				stack = stack[:n]
			}
		case opBool:
			if len(stack) < 1 {
				return bad()
			}
			if _, ok := stack[len(stack)-1].(bool); !ok {
				return fail("unsupported expression or type")
			}
		case opJump:
			pc = i.n - 1
		case opBranch:
			if len(stack) < 1 {
				return bad()
			}
			n := len(stack) - 1
			b, ok := stack[n].(bool)
			if !ok {
				if i.name == "choose" {
					return fail("choose needs boolean")
				}
				return fail("if needs boolean")
			}
			stack[n] = nil
			stack = stack[:n]
			if !b {
				pc = i.n - 1
			}
		case opRepeatBegin:
			if len(stack) < 1 {
				return bad()
			}
			last := len(stack) - 1
			n, err := repeatCount(stack[last])
			if err != nil {
				return nil, false, err
			}
			stack[last] = nil
			stack = stack[:last]
			if n == 0 {
				pc = i.n - 1
				continue
			}
			if nl >= len(loops) {
				return bad()
			}
			loops[nl] = n
			nl++
		case opRepeatNext:
			if nl == 0 {
				return bad()
			}
			loops[nl-1]--
			if loops[nl-1] > 0 {
				pc = i.n - 1
			} else {
				nl--
			}
		case opScope:
			scopes = append(scopes, env)
			local := make(map[string]any, len(env))
			for k, a := range env {
				local[k] = a
			}
			env = local
		case opUnscope:
			if len(scopes) < 1 {
				return bad()
			}
			n := len(scopes) - 1
			env = scopes[n]
			scopes[n] = nil
			scopes = scopes[:n]
		case opLet, opEmit, opReturn, opAssert:
			if len(stack) < 1 {
				return bad()
			}
			n := len(stack) - 1
			a := stack[n]
			stack[n] = nil
			stack = stack[:n]
			switch i.op {
			case opLet:
				_, fn := v.p.funcs[i.name]
				if reserved(i.name) || fn {
					return fail("reserved name")
				}
				if _, ok := env[i.name]; ok {
					return fail("duplicate name")
				}
				env[i.name] = a
			case opEmit:
				line := fmt.Sprintln(a)
				if v.out.Len()+len(line) > v.limits.OutputBytes {
					return fail("output limit")
				}
				v.out.WriteString(line)
			if v.values != nil {
				if err := v.values.add(a); err != nil { return nil, false, err }
			}
			case opAssert:
				b, ok := a.(bool)
				if !ok {
					return fail("assert needs boolean")
				}
				if !b {
					return fail("assertion failed")
				}
			case opReturn:
				return a, true, nil
			}
		case opCallBegin:
			f, ok := v.p.funcs[i.name]
			if !ok {
				return fail("unknown local function " + i.name)
			}
			if len(f.params) != i.n {
				return fail("argument count mismatch")
			}
			if v.calls >= MaxCallDepth {
				return fail("call depth limit")
			}
			v.calls++
		case opArg:
			f := v.p.funcs[i.name]
			if len(stack) < 1 || i.n >= len(f.params) {
				return bad()
			}
			if !hasType(stack[len(stack)-1], f.params[i.n].typ) {
				return fail("argument type mismatch")
			}
		case opInvoke:
			f := v.p.funcs[i.name]
			if len(stack) < i.n || len(f.params) != i.n {
				return bad()
			}
			n := len(stack) - i.n
			local := make(map[string]any, i.n)
			for j, p := range f.params {
				local[p.name] = stack[n+j]
				stack[n+j] = nil
			}
			stack = stack[:n]
			a, returned, e := v.exec(f.code, local)
			v.calls--
			if e != nil {
				return nil, false, e
			}
			if !returned {
				return fail("missing return")
			}
			if !hasType(a, f.result) {
				return fail("return type mismatch")
			}
			stack = append(stack, a)
		case opBuiltinArg:
			if len(stack) < 1 {
				return bad()
			}
			if !hasType(stack[len(stack)-1], builtinType(i.name, i.n)) {
				return fail("argument type mismatch")
			}
		case opBuiltin:
			if i.n < 0 || len(stack) < i.n {
				return bad()
			}
			n := len(stack) - i.n
			a, e := applyBuiltin(i.name, stack[n:], &v.listElements, v.limits.ListElements, func() error {
				if err := executionErr(v.ctx); err != nil { return err }
				if v.left == 0 { return fmt.Errorf("instruction budget exhausted") }
				v.left--; v.used++
				if v.trace != nil { pos, _ := i.value.(sourcePosition); v.trace.record(traversalEvent(i.name), pos) }
				return nil
			})
			if e != nil {
				return nil, false, e
			}
			clear(stack[n:])
			stack = append(stack[:n], a)
		case opNativeObject:
			if v.objectBudget == nil {
				return bad()
			}
			names, ok := i.value.([]string)
			if !ok || i.n != len(names) || i.n > maxObjectFields || len(stack) < i.n {
				return bad()
			}
			n := len(stack) - i.n
			a, err := v.buildNativeObject(names, stack[n:])
			if err != nil {
				return nil, false, err
			}
			clear(stack[n:])
			stack = append(stack[:n], a)
		case opNativeSelector:
			if v.objectBudget == nil || len(stack) < 1 {
				return bad()
			}
			n := len(stack) - 1
			o, ok := stack[n].(*nativeObject)
			if !ok || o == nil {
				return fail("object selector requires object receiver")
			}
			a, ok := o.lookup(i.name)
			if !ok {
				return fail("unknown object field " + i.name)
			}
			stack[n] = a
		case opNativeObjectQuery:
			if v.objectBudget == nil || nativeObjectQueryArity(i.name) == 0 || i.n != nativeObjectQueryArity(i.name) || len(stack) < i.n {
				return bad()
			}
			n := len(stack) - i.n
			a, err := applyNativeObjectQuery(i.name, stack[n:])
			if err != nil {
				return nil, false, err
			}
			clear(stack[n:])
			stack = append(stack[:n], a)
		case opNativeCollection:
			if v.objectBudget == nil || !validCollectionArity(i.name, i.n) || len(stack) < i.n {
				return bad()
			}
			n := len(stack)-i.n
			a, err := applyNativeCollectionWithBulkFuel(v.ctx, i.name, stack[n:], v.objectBudget, v.collectionTick, v.collectionFuelMany)
			if err != nil { return nil, false, err }
			clear(stack[n:])
			stack = append(stack[:n], a)
		case opTrap:
			return fail(i.name)
		default:
			return bad()
		}
	}
	if len(stack) != 0 || len(scopes) != 0 || nl != 0 {
		return bad()
	}
	return nil, false, nil
}

// Execute runs an immutable compiled program with a fresh budget and state.
func (p *Program) Execute(budget int) (Result, error) {
	return p.ExecuteWithLimits(DefaultLimits(budget))
}
func (p *Program) ExecuteWithLimits(limits Limits) (Result, error) {
	return p.ExecuteContext(context.Background(), limits)
}

func (p *Program) ExecuteContext(ctx context.Context, limits Limits) (Result, error) {
	return p.executeContext(ctx, limits, nil)
}

func (p *Program) executeContext(ctx context.Context, limits Limits, trace *traceRecorder) (Result, error) {
	return p.executeCollected(ctx, limits, trace, nil)
}

func (p *Program) executeCollected(ctx context.Context, limits Limits, trace *traceRecorder, values *valueCollector) (Result, error) {
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	if p == nil || p.funcs == nil {
		return Result{}, fmt.Errorf("invalid program")
	}
	if e := limits.Validate(); e != nil {
		return Result{}, e
	}
	v := &vm{ctx: ctx, p: p, left: limits.Fuel, limits: limits, trace: trace, values: values}
	if _, _, e := v.exec(p.main, map[string]any{}); e != nil {
		return Result{}, e
	}
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	return Result{v.out.String(), v.used}, nil
}
func RunBytecode(src string, budget int) (Result, error) {
	return RunBytecodeWithLimits(src, DefaultLimits(budget))
}
func RunBytecodeWithLimits(src string, limits Limits) (Result, error) {
	return RunBytecodeContext(context.Background(), src, limits)
}

func RunBytecodeContext(ctx context.Context, src string, limits Limits) (Result, error) {
	if err := executionErr(ctx); err != nil {
		return Result{}, err
	}
	if e := limits.Validate(); e != nil {
		return Result{}, e
	}
	p, e := Compile(src)
	if e != nil {
		return Result{}, e
	}
	return p.ExecuteContext(ctx, limits)
}
