package core

import (
	"fmt"
	"go/ast"
	"go/token"
	"math"
	"strconv"
)

// Direct WASM v1: a closed, statically checked integer/boolean subset. No
// imports, interpreter, dynamic bytecode or exported memory. Result access is
// gated by a published count; traps invalidate the previous and current run.
const MaxDirectWASMBytes = 2 << 20

type wasmCode []byte

func (w *wasmCode) op(b ...byte) { *w = append(*w, b...) }
func (w *wasmCode) u(n uint32) {
	for n >= 128 {
		w.op(byte(n) | 128)
		n >>= 7
	}
	w.op(byte(n))
}
func (w *wasmCode) s(n int64) {
	for {
		b := byte(n) & 127
		n >>= 7
		if (n == 0 && b&64 == 0) || (n == -1 && b&64 != 0) {
			w.op(b)
			return
		}
		w.op(b | 128)
	}
}
func (w *wasmCode) con(n int64)                 { w.op(0x42); w.s(n) }
func (w *wasmCode) local(op byte, n uint32)     { w.op(op); w.u(n) }
func (w *wasmCode) get(n uint32)                { w.local(0x20, n) }
func (w *wasmCode) set(n uint32)                { w.local(0x21, n) }
func (w *wasmCode) trapIf()                     { w.op(0x04, 0x40, 0x00, 0x0b) }
func (w *wasmCode) vec(b []byte)                { w.u(uint32(len(b))); w.op(b...) }
func (w *wasmCode) section(id byte, b wasmCode) { w.op(id); w.vec(b) }

type wasmVar struct {
	index uint32
	typ   string
}
type wasmCompiler struct {
	w      wasmCode
	locals uint32
	limits Limits
}

func (c *wasmCompiler) alloc() uint32 { n := c.locals; c.locals++; return n }
func (c *wasmCompiler) tick() {
	w := &c.w
	w.get(0)
	w.con(int64(c.limits.Fuel))
	w.op(0x59)
	w.trapIf()
	w.get(0)
	w.con(1)
	w.op(0x7c)
	w.set(0)
} // >= signed
func wasmEnv(e map[string]wasmVar) map[string]wasmVar {
	n := make(map[string]wasmVar, len(e))
	for k, v := range e {
		n[k] = v
	}
	return n
}
func (c *wasmCompiler) expr(x ast.Expr, env map[string]wasmVar, d int) (string, error) {
	if d > 64 {
		return "", fmt.Errorf("direct WASM expression depth")
	}
	c.tick()
	w := &c.w
	bad := func() (string, error) { return "", fmt.Errorf("unsupported direct WASM expression") }
	switch v := x.(type) {
	case *ast.ParenExpr:
		return c.expr(v.X, env, d+1)
	case *ast.Ident:
		if v.Name == "true" {
			w.con(1)
			return "bool", nil
		}
		if v.Name == "false" {
			w.con(0)
			return "bool", nil
		}
		a, ok := env[v.Name]
		if !ok {
			return bad()
		}
		w.get(a.index)
		return a.typ, nil
	case *ast.BasicLit:
		if v.Kind != token.INT {
			return bad()
		}
		n, e := strconv.ParseInt(v.Value, 10, 64)
		if e != nil {
			return "", e
		}
		w.con(n)
		return "int", nil
	case *ast.UnaryExpr:
		typ, e := c.expr(v.X, env, d+1)
		if e != nil {
			return "", e
		}
		if v.Op == token.NOT && typ == "bool" {
			w.op(0x50, 0xad)
			return "bool", nil
		}
		if v.Op != token.SUB || typ != "int" {
			return bad()
		}
		a := c.alloc()
		w.set(a)
		w.get(a)
		w.con(math.MinInt64)
		w.op(0x51)
		w.trapIf()
		w.con(0)
		w.get(a)
		w.op(0x7d)
		return "int", nil
	case *ast.BinaryExpr:
		a, e := c.expr(v.X, env, d+1)
		if e != nil {
			return "", e
		}
		if v.Op == token.LAND || v.Op == token.LOR {
			if a != "bool" {
				return bad()
			}
			w.op(0xa7, 0x04, 0x7e)
			if v.Op == token.LOR {
				w.con(1)
			} else {
				b, e := c.expr(v.Y, env, d+1)
				if e != nil {
					return "", e
				}
				if b != "bool" {
					return bad()
				}
			}
			w.op(0x05)
			if v.Op == token.LAND {
				w.con(0)
			} else {
				b, e := c.expr(v.Y, env, d+1)
				if e != nil {
					return "", e
				}
				if b != "bool" {
					return bad()
				}
			}
			w.op(0x0b)
			return "bool", nil
		}
		b, e := c.expr(v.Y, env, d+1)
		if e != nil {
			return "", e
		}
		if a != b {
			return bad()
		}
		switch v.Op {
		case token.EQL:
			w.op(0x51, 0xad)
			return "bool", nil
		case token.NEQ:
			w.op(0x52, 0xad)
			return "bool", nil
		}
		if a != "int" {
			return bad()
		}
		switch v.Op {
		case token.LSS:
			w.op(0x53, 0xad)
			return "bool", nil
		case token.GTR:
			w.op(0x55, 0xad)
			return "bool", nil
		case token.LEQ:
			w.op(0x57, 0xad)
			return "bool", nil
		case token.GEQ:
			w.op(0x59, 0xad)
			return "bool", nil
		case token.QUO:
			w.op(0x7f)
			return "int", nil // WASM traps on zero and Min/-1
		case token.REM:
			w.op(0x81)
			return "int", nil
		case token.ADD, token.SUB, token.MUL:
			y, x, z := c.alloc(), c.alloc(), c.alloc()
			w.set(y)
			w.set(x)
			w.get(x)
			w.get(y)
			switch v.Op {
			case token.ADD:
				w.op(0x7c)
			case token.SUB:
				w.op(0x7d)
			case token.MUL:
				w.op(0x7e)
			}
			w.set(z)
			if v.Op == token.MUL { // if y!=0: z/y must equal x; Min/-1 traps automatically.
				w.get(y)
				w.op(0x50, 0x45, 0x04, 0x40)
				w.get(z)
				w.get(y)
				w.op(0x7f)
				w.get(x)
				w.op(0x52)
				w.trapIf()
				w.op(0x0b)
			} else {
				w.get(x)
				if v.Op == token.ADD {
					w.get(z)
				} else {
					w.get(y)
				}
				w.op(0x85)
				if v.Op == token.ADD {
					w.get(y)
				} else {
					w.get(x)
				}
				w.get(z)
				w.op(0x85, 0x83)
				w.con(0)
				w.op(0x53)
				w.trapIf()
			}
			w.get(z)
			return "int", nil
		}
	case *ast.CallExpr:
		id, ok := v.Fun.(*ast.Ident)
		if !ok || id.Name != "choose" || len(v.Args) != 3 {
			return bad()
		}
		a, e := c.expr(v.Args[0], env, d+1)
		if e != nil {
			return "", e
		}
		if a != "bool" {
			return bad()
		}
		w.op(0xa7, 0x04, 0x7e)
		b, e := c.expr(v.Args[1], env, d+1)
		if e != nil {
			return "", e
		}
		w.op(0x05)
		z, e := c.expr(v.Args[2], env, d+1)
		if e != nil {
			return "", e
		}
		if b != z {
			return bad()
		}
		w.op(0x0b)
		return b, nil
	}
	return bad()
}
func (c *wasmCompiler) block(p []stmt, env map[string]wasmVar) error {
	w := &c.w
	for _, s := range p {
		if s.fn != nil {
			return fmt.Errorf("direct WASM v1 does not support user functions")
		}
		c.tick()
		typ, e := c.expr(s.expr, env, 0)
		if e != nil {
			return e
		}
		switch s.kind {
		case "let":
			n := c.alloc()
			w.set(n)
			env[s.name] = wasmVar{n, typ}
		case "assert":
			w.op(0x50)
			w.trapIf()
		case "emit":
			n := c.alloc()
			w.set(n)
			w.get(2)
			if typ == "bool" {
				w.get(n)
				w.op(0xa7, 0x04, 0x7e)
				w.con(5)
				w.op(0x05)
				w.con(6)
				w.op(0x0b)
			} else {
				w.get(n)
				w.local(0x10, 0)
			}
			w.op(0x7c)
			w.set(2)
			w.get(2)
			w.con(int64(c.limits.OutputBytes))
			w.op(0x55)
			w.trapIf()
			// fixed private memory, 16 bytes per record, at most Fuel emits.
			w.get(1)
			w.con(16)
			w.op(0x7e, 0xa7, 0x41)
			if typ == "bool" {
				w.s(2)
			} else {
				w.s(1)
			}
			w.op(0x36, 0x02, 0x00)
			w.get(1)
			w.con(16)
			w.op(0x7e, 0xa7)
			w.get(n)
			w.op(0x37, 0x03, 0x08)
			w.get(1)
			w.con(1)
			w.op(0x7c)
			w.set(1)
		case "if":
			w.op(0xa7, 0x04, 0x40)
			if e := c.block(s.yes, wasmEnv(env)); e != nil {
				return e
			}
			w.op(0x05)
			if e := c.block(s.no, wasmEnv(env)); e != nil {
				return e
			}
			w.op(0x0b)
		case "repeat":
			n := c.alloc()
			w.set(n)
			w.get(n)
			w.con(0)
			w.op(0x53)
			w.get(n)
			w.con(MaxRepeat)
			w.op(0x55, 0x72)
			w.trapIf()
			w.op(0x02, 0x40, 0x03, 0x40)
			w.get(n)
			w.op(0x50, 0x0d, 0x01)
			c.tick()
			if e := c.block(s.yes, wasmEnv(env)); e != nil {
				return e
			}
			w.get(n)
			w.con(1)
			w.op(0x7d)
			w.set(n)
			w.op(0x0c, 0x00, 0x0b, 0x0b)
		default:
			return fmt.Errorf("unsupported direct WASM statement")
		}
		if len(*w) > MaxDirectWASMBytes {
			return fmt.Errorf("direct WASM code limit")
		}
	}
	return nil
}
func wasmBody(code wasmCode, locals uint32) wasmCode {
	var b wasmCode
	if locals == 0 {
		b.u(0)
	} else {
		b.u(1)
		b.u(locals)
		b.op(0x7e)
	}
	b.op(code...)
	b.op(0x0b)
	return b
}

// GenerateDirectWASM returns a standalone WebAssembly v1 module with exports
// run() -> i32, count() -> i32, steps() -> i32, kind(i32) -> i32 and
// value(i32) -> i64. kind 1=int, 2=bool. Traps invalidate count and steps;
// getters trap on invalid index. Output budget counts legacy decimal text bytes.
// No wall clock, cancellation or host I/O. Host must authorize at generation.
func GenerateDirectWASM(src string, limits Limits, policy Permissions) ([]byte, error) {
	if e := limits.Validate(); e != nil {
		return nil, e
	}
	if e := Authorize(src, policy); e != nil {
		return nil, e
	}
	if _, e := Check(src); e != nil {
		return nil, e
	}
	p, e := parse(src)
	if e != nil {
		return nil, e
	}
	c := wasmCompiler{locals: 3, limits: limits}
	w := &c.w
	w.con(0)
	w.local(0x24, 0)
	w.con(0)
	w.local(0x24, 1)
	if e = c.block(p, map[string]wasmVar{}); e != nil {
		return nil, e
	}
	w.get(1)
	w.local(0x24, 0)
	w.get(0)
	w.local(0x24, 1)
	w.get(1)
	w.op(0xa7)
	// decimal length helper: count sign and newline, divide toward zero repeatedly.
	var length wasmCode
	length.con(2)
	length.get(0)
	length.con(0)
	length.op(0x53, 0xad, 0x7c)
	length.set(1)
	length.op(0x02, 0x40, 0x03, 0x40)
	length.get(0)
	length.con(10)
	length.op(0x7f)
	length.set(0)
	length.get(0)
	length.op(0x50, 0x0d, 0x01)
	length.get(1)
	length.con(1)
	length.op(0x7c)
	length.set(1)
	length.op(0x0c, 0, 0x0b, 0x0b)
	length.get(1)
	getter := func(kind bool) wasmCode {
		var b wasmCode
		b.get(0)
		b.op(0xad)
		b.local(0x23, 0)
		b.op(0x5a)
		b.trapIf()
		b.get(0)
		b.op(0x41, 0x10, 0x6c)
		if kind {
			b.op(0x28, 0x02, 0x00)
		} else {
			b.op(0x29, 0x03, 0x08)
		}
		return b
	} // unsigned >=
	var count, steps wasmCode
	count.local(0x23, 0)
	count.op(0xa7)
	steps.local(0x23, 1)
	steps.op(0xa7)
	m := wasmCode{0, 97, 115, 109, 1, 0, 0, 0}
	m.section(1, wasmCode{4, 0x60, 1, 0x7e, 1, 0x7e, 0x60, 0, 1, 0x7f, 0x60, 1, 0x7f, 1, 0x7f, 0x60, 1, 0x7f, 1, 0x7e})
	m.section(3, wasmCode{6, 0, 1, 1, 1, 2, 3})
	m.section(5, wasmCode{1, 1, 3, 3})
	m.section(6, wasmCode{2, 0x7e, 1, 0x42, 0, 0x0b, 0x7e, 1, 0x42, 0, 0x0b})
	var ex wasmCode
	ex.u(5)
	for i, n := range []string{"run", "count", "steps", "kind", "value"} {
		ex.vec([]byte(n))
		ex.op(0)
		ex.u(uint32(i + 1))
	}
	m.section(7, ex)
	var bodies wasmCode
	bodies.u(6)
	for _, b := range []wasmCode{wasmBody(length, 1), wasmBody(c.w, c.locals), wasmBody(count, 0), wasmBody(steps, 0), wasmBody(getter(true), 0), wasmBody(getter(false), 0)} {
		bodies.vec(b)
	}
	m.section(10, bodies)
	if len(m) > MaxDirectWASMBytes {
		return nil, fmt.Errorf("direct WASM module limit")
	}
	return m, nil
}
