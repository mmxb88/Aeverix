package core

import (
	"fmt"
	"go/ast"
	"go/token"
	"strconv"
	"strings"
)

// MaxDirectC99Bytes bounds generated translation units, not C compiler memory.
const MaxDirectC99Bytes = 2 << 20

// Portable C99 checked arithmetic. Each operand is evaluated in a separate
// generated statement before calling a helper, avoiding C evaluation order
// ambiguity. No signed overflowing expression is evaluated.
const directCRuntime = `#include <stdint.h>
#include <inttypes.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#if CHAR_BIT != 8
#error AEVRIX requires eight-bit bytes
#endif
static unsigned fuel = AEV_FUEL;
static unsigned char output[AEV_OUTPUT + 1];
static size_t used;
static void fail(const char *msg) { fputs(msg, stderr); fputc('\n', stderr); exit(1); }
static void tick(void) { if (!fuel) fail("instruction budget exhausted"); --fuel; }
static int64_t add(int64_t a,int64_t b) {
 if ((b>0 && a>INT64_MAX-b)||(b<0 && a<INT64_MIN-b)) fail("integer overflow");
 return a+b;
}
static int64_t sub(int64_t a,int64_t b) {
 if ((b>0 && a<INT64_MIN+b)||(b<0 && a>INT64_MAX+b)) fail("integer overflow");
 return a-b;
}
static int64_t mul(int64_t a,int64_t b) {
 if ((a>0 && b>0 && a>INT64_MAX/b)||(a>0 && b<0 && b<INT64_MIN/a)||
     (a<0 && b>0 && a<INT64_MIN/b)||(a<0 && b<0 && a<INT64_MAX/b)) fail("integer overflow");
 return a*b;
}
static int64_t quot(int64_t a,int64_t b) {
 if (!b) fail("division by zero");
 if (a==INT64_MIN && b==-1) fail("integer overflow");
 return a/b;
}
static int64_t rem(int64_t a,int64_t b) {
 if (!b) fail("division by zero");
 if (a==INT64_MIN && b==-1) return 0;
 return a%b;
}
static int64_t neg(int64_t a) { if (a==INT64_MIN) fail("unsupported expression or type"); return -a; }
static void emit_value(int64_t a,int boolean) {
 char line[32];
 int n=boolean ? snprintf(line,sizeof line,"%s\n",a?"true":"false") : snprintf(line,sizeof line,"%" PRId64 "\n",a);
 if (n<0 || (size_t)n>=sizeof line) { fail("format failure"); return; }
 if (used>(size_t)AEV_OUTPUT || (size_t)n>(size_t)AEV_OUTPUT-used) { fail("output limit"); return; }
 memcpy(output+used,line,(size_t)n); used+=(size_t)n;
}
int main(void) {
 /* Keep portable -Wunused-function builds clean even for empty programs. */
 (void)tick; (void)add; (void)sub; (void)mul; (void)quot; (void)rem; (void)neg; (void)emit_value;
`

type cDirectVar struct{ name, typ string }
type cDirectCompiler struct {
	b    strings.Builder
	next int
	err  error
}

func (c *cDirectCompiler) line(format string, args ...any) {
	if c.err != nil {
		return
	}
	fmt.Fprintf(&c.b, format, args...)
	c.b.WriteByte('\n')
	if c.b.Len() > MaxDirectC99Bytes {
		c.err = fmt.Errorf("direct C99 code limit")
	}
}
func (c *cDirectCompiler) alloc() string { c.next++; return fmt.Sprintf("v%d", c.next) }
func (c *cDirectCompiler) val(typ, format string, args ...any) cDirectVar {
	n := c.alloc()
	c.line("int64_t %s = %s; (void)%s;", n, fmt.Sprintf(format, args...), n)
	return cDirectVar{n, typ}
}
func directCEnv(e map[string]cDirectVar) map[string]cDirectVar {
	n := make(map[string]cDirectVar, len(e))
	for k, v := range e {
		n[k] = v
	}
	return n
}
func (c *cDirectCompiler) expr(x ast.Expr, env map[string]cDirectVar, d int) (cDirectVar, error) {
	bad := func() (cDirectVar, error) { return cDirectVar{}, fmt.Errorf("unsupported direct C99 expression") }
	if c.err != nil {
		return cDirectVar{}, c.err
	}
	if d > 64 {
		return bad()
	}
	c.line("tick();")
	switch v := x.(type) {
	case *ast.ParenExpr:
		return c.expr(v.X, env, d+1)
	case *ast.Ident:
		if v.Name == "true" {
			return c.val("bool", "1"), nil
		}
		if v.Name == "false" {
			return c.val("bool", "0"), nil
		}
		a, ok := env[v.Name]
		if !ok {
			return bad()
		}
		return a, nil
	case *ast.BasicLit:
		if v.Kind != token.INT {
			return bad()
		}
		n, e := strconv.ParseInt(v.Value, 10, 64)
		if e != nil {
			return cDirectVar{}, e
		}
		return c.val("int", "INT64_C(%d)", n), nil
	case *ast.UnaryExpr:
		a, e := c.expr(v.X, env, d+1)
		if e != nil {
			return a, e
		}
		if v.Op == token.NOT && a.typ == "bool" {
			return c.val("bool", "!%s", a.name), nil
		}
		if v.Op == token.SUB && a.typ == "int" {
			return c.val("int", "neg(%s)", a.name), nil
		}
		return bad()
	case *ast.BinaryExpr:
		a, e := c.expr(v.X, env, d+1)
		if e != nil {
			return a, e
		}
		if v.Op == token.LAND || v.Op == token.LOR {
			if a.typ != "bool" {
				return bad()
			}
			r := c.val("bool", "%s", a.name)
			condition := a.name
			if v.Op == token.LOR {
				condition = "!" + condition
			}
			c.line("if (%s) {", condition)
			b, e := c.expr(v.Y, env, d+1)
			if e != nil {
				return b, e
			}
			if b.typ != "bool" {
				return bad()
			}
			c.line("%s = %s;", r.name, b.name)
			c.line("}")
			return r, nil
		}
		b, e := c.expr(v.Y, env, d+1)
		if e != nil {
			return b, e
		}
		if a.typ != b.typ {
			return bad()
		}
		switch v.Op {
		case token.EQL, token.NEQ:
			return c.val("bool", "%s %s %s", a.name, v.Op.String(), b.name), nil
		}
		if a.typ != "int" {
			return bad()
		}
		switch v.Op {
		case token.LSS, token.LEQ, token.GTR, token.GEQ:
			return c.val("bool", "%s %s %s", a.name, v.Op.String(), b.name), nil
		}
		op := map[token.Token]string{token.ADD: "add", token.SUB: "sub", token.MUL: "mul", token.QUO: "quot", token.REM: "rem"}[v.Op]
		if op == "" {
			return bad()
		}
		return c.val("int", "%s(%s,%s)", op, a.name, b.name), nil
	case *ast.CallExpr:
		id, ok := v.Fun.(*ast.Ident)
		if !ok || id.Name != "choose" || len(v.Args) != 3 {
			return bad()
		}
		a, e := c.expr(v.Args[0], env, d+1)
		if e != nil {
			return a, e
		}
		if a.typ != "bool" {
			return bad()
		}
		r := c.alloc()
		c.line("int64_t %s;", r)
		c.line("if (%s) {", a.name)
		b, e := c.expr(v.Args[1], env, d+1)
		if e != nil {
			return b, e
		}
		c.line("%s = %s;", r, b.name)
		c.line("} else {")
		z, e := c.expr(v.Args[2], env, d+1)
		if e != nil {
			return z, e
		}
		if b.typ != z.typ {
			return bad()
		}
		c.line("%s = %s;", r, z.name)
		c.line("} (void)%s;", r)
		return cDirectVar{r, b.typ}, nil
	}
	return bad()
}
func (c *cDirectCompiler) block(p []stmt, env map[string]cDirectVar) error {
	for _, s := range p {
		if c.err != nil {
			return c.err
		}
		if s.fn != nil {
			return fmt.Errorf("direct C99 v1 does not support user functions")
		}
		c.line("tick();")
		v, e := c.expr(s.expr, env, 0)
		if e != nil {
			return e
		}
		switch s.kind {
		case "let":
			env[s.name] = v
		case "emit":
			b := 0
			if v.typ == "bool" {
				b = 1
			}
			c.line("emit_value(%s,%d);", v.name, b)
		case "assert":
			c.line("if (!%s) fail(\"assertion failed\");", v.name)
		case "if":
			c.line("if (%s) {", v.name)
			if e = c.block(s.yes, directCEnv(env)); e != nil {
				return e
			}
			c.line("} else {")
			if e = c.block(s.no, directCEnv(env)); e != nil {
				return e
			}
			c.line("}")
		case "repeat":
			n := c.alloc()
			c.line("int64_t %s = %s;", n, v.name)
			c.line("if (%s < 0 || %s > %d) fail(\"repeat count limit\");", n, n, MaxRepeat)
			c.line("for (; %s > 0; --%s) {", n, n)
			c.line("tick();")
			if e = c.block(s.yes, directCEnv(env)); e != nil {
				return e
			}
			c.line("}")
		default:
			return fmt.Errorf("unsupported direct C99 statement")
		}
	}
	return c.err
}

// GenerateDirectC99 lowers the closed int/bool subset to C99 statements. It
// neither invokes a C compiler nor embeds a VM. Output is published only after
// successful language execution; host I/O failure can still be partial.
// Budgets are fixed at generation, and host authorization is required.
func GenerateDirectC99(src string, limits Limits, policy Permissions) (string, error) {
	if e := limits.Validate(); e != nil {
		return "", e
	}
	if e := Authorize(src, policy); e != nil {
		return "", e
	}
	if _, e := Check(src); e != nil {
		return "", e
	}
	p, e := parse(src)
	if e != nil {
		return "", e
	}
	c := &cDirectCompiler{}
	c.line("/* AEVRIX direct C99 v1: statically lowered int/bool subset. */")
	c.line("#define AEV_FUEL %d", limits.Fuel)
	c.line("#define AEV_OUTPUT %d", limits.OutputBytes)
	c.line("%s", directCRuntime)
	if e = c.block(p, map[string]cDirectVar{}); e != nil {
		return "", e
	}
	c.line("return fwrite(output,1,used,stdout)!=used || fflush(stdout)!=0 ? 1 : 0;")
	c.line("}")
	if c.err != nil {
		return "", c.err
	}
	return c.b.String(), nil
}
