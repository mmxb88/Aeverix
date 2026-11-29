package core

import (
	"bytes"
	_ "embed"
	"fmt"
	"go/token"
	"math"
	"sort"
)

//go:embed c99/runtime.c.txt
var c99Runtime string

// cString encodes every byte as exactly three octal digits. Source data never
// becomes C syntax, identifiers, directives or format strings.
func cString(s string) string {
	var b bytes.Buffer
	// C99 only guarantees support for string literals up to 4095 characters.
	// Large values use a byte array instead, including a terminating NUL.
	if len(s) > 4095 {
		b.WriteString("((const char *)(const unsigned char[]){")
		for i := 0; i < len(s); i++ {
			fmt.Fprintf(&b, "%d,", s[i])
		}
		b.WriteString("0})")
		return b.String()
	}
	b.WriteByte('"')
	for i := 0; i < len(s); i++ {
		fmt.Fprintf(&b, `\%03o`, s[i])
	}
	b.WriteByte('"')
	return b.String()
}

// GenerateC99 emits a self-contained C99 translation unit with immutable
// bytecode and a portable, bounded runtime. It does not invoke a compiler.
func GenerateC99(src string) (string, error) {
 return GenerateC99WithLimits(src,DefaultLimits(MaxSteps))
}
func GenerateC99WithLimits(src string,limits Limits) (string,error) {
 if e:=limits.Validate();e!=nil{return "",e}
	p, e := Compile(src)
	if e != nil {
		return "", e
	}
	var b bytes.Buffer
	b.WriteString("/* AEVRIX reconstruction: generated C99 bytecode image. */\n")
	b.WriteString("#include <stdint.h>\n#include <inttypes.h>\n#include <stddef.h>\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <errno.h>\n#include <limits.h>\n#if CHAR_BIT != 8\n#error AEVRIX requires eight-bit bytes\n#endif\n")
	fmt.Fprintf(&b, "#define MAX_STEPS %d\n#define MAX_BYTES %d\n#define LIST_LIMIT %d\n#define MAX_STACK %d\n#define MAX_CALLS %d\n#define MAX_REPEAT %d\n", limits.Fuel, limits.OutputBytes, limits.ListElements, MaxStack, MaxCallDepth, MaxRepeat)
	for i, n := range []string{"TICK", "PUSH", "LOAD", "UNARY", "BINARY", "LOGICAL", "BOOL", "JUMP", "BRANCH", "SCOPE", "UNSCOPE", "LET", "EMIT", "RETURN", "CALL_BEGIN", "ARG", "INVOKE", "TRAP", "ASSERT", "BUILTIN_ARG", "BUILTIN", "REPEAT_BEGIN", "REPEAT_NEXT"} {
		fmt.Fprintf(&b, "#define OP_%s %d\n", n, i)
	}
	for _, t := range []struct {
		n string
		t token.Token
	}{{"NOT", token.NOT}, {"SUB", token.SUB}, {"ADD", token.ADD}, {"MUL", token.MUL}, {"QUO", token.QUO}, {"REM", token.REM}, {"EQ", token.EQL}, {"NE", token.NEQ}, {"LT", token.LSS}, {"LE", token.LEQ}, {"GT", token.GTR}, {"GE", token.GEQ}, {"AND", token.LAND}, {"OR", token.LOR}} {
		fmt.Fprintf(&b, "#define TK_%s %d\n", t.n, t.t)
	}
	b.WriteString(`typedef struct { int type; int64_t n; const char *s; size_t len; } Value;
typedef struct { int op, n, tok; const char *name; Value v; } Ins;
typedef struct { const char *name; int type; } Param;
typedef struct { const char *name; const Param *params; size_t argc; int result; const Ins *code; size_t count; } Fn;
`)
	names := make([]string, 0, len(p.funcs))
	for n := range p.funcs {
		names = append(names, n)
	}
	sort.Strings(names)
	typ := func(s string) int {
		switch s {
		case "int":
			return 1
		case "bool":
			return 2
		case "string":
			return 3
		case "ints":
			return 4
		}
		return 0
	}
	emitCode := func(name string, code []instruction) {
		fmt.Fprintf(&b, "static const Ins %s[] = {\n", name)
		if len(code) == 0 {
			b.WriteString("{0,0,0,0,{0,0,0,0}},\n")
		}
		for _, i := range code {
			v := "{0,0,0,0}"
			switch x := i.value.(type) {
			case int64:
				var n string
				if x == math.MinInt64 {
					n = "INT64_MIN"
				} else {
					n = fmt.Sprintf("INT64_C(%d)", x)
				}
				v = fmt.Sprintf("{1,%s,0,0}", n)
			case bool:
				n := 0
				if x {
					n = 1
				}
				v = fmt.Sprintf("{2,%d,0,0}", n)
			case string:
				v = fmt.Sprintf("{3,0,%s,%d}", cString(x), len(x))
			}
			fmt.Fprintf(&b, "{%d,%d,%d,%s,%s},\n", i.op, i.n, i.tok, cString(i.name), v)
		}
		b.WriteString("};\n")
	}
	emitCode("main_code", p.main)
	for i, n := range names {
		f := p.funcs[n]
		emitCode(fmt.Sprintf("code_%d", i), f.code)
		fmt.Fprintf(&b, "static const Param params_%d[] = {\n", i)
		if len(f.params) == 0 {
			b.WriteString("{0,0},\n")
		}
		for _, p := range f.params {
			fmt.Fprintf(&b, "{%s,%d},\n", cString(p.name), typ(p.typ))
		}
		b.WriteString("};\n")
	}
	b.WriteString("static const Fn functions[] = {\n")
	if len(names) == 0 {
		b.WriteString("{0,0,0,0,0,0},\n")
	}
	for i, n := range names {
		f := p.funcs[n]
		fmt.Fprintf(&b, "{%s,params_%d,%d,%d,code_%d,%d},\n", cString(n), i, len(f.params), typ(f.result), i, len(f.code))
	}
	b.WriteString("};\n")
	fmt.Fprintf(&b, "static const size_t function_count=%d, main_count=%d;\n", len(names), len(p.main))
	b.WriteString(c99Runtime)
	return b.String(), nil
}
