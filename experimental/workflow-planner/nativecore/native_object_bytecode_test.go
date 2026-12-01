package core

import (
	"context"
	"errors"
	"fmt"
	"math/rand"
	"strings"
	"sync"
	"testing"
	"time"
)

func equalNativeObjectBytecode(t testing.TB, src string, l Limits, policy Permissions, nodes, bytes int) {
	t.Helper()
	a, e := runNativeObjectProgram(context.Background(), src, l, policy, nodes, bytes)
	b, f := runNativeObjectBytecode(context.Background(), src, l, policy, nodes, bytes)
	if a != b || (e == nil) != (f == nil) || (e != nil && e.Error() != f.Error()) {
		t.Fatalf("fuel=%d nodes=%d bytes=%d src=%q ref=%+v %v vm=%+v %v", l.Fuel, nodes, bytes, src, a, e, b, f)
	}
	if e != nil && a != (Result{}) {
		t.Fatal("partial result", a, e)
	}
}

func TestNativeObjectBytecodeParity(t *testing.T) {
	grant := Permissions{AllowEmit: true}
	for _, src := range []string{
		`let x = {a: {b: 42}}; emit x.a.b;`,
		`let x = {}; let y = x; emit 7;`,
		`let x = {z: 21, a: true}; emit x.z * 2; assert x.a;`,
		`fn f(x: int): int = ({a: x * 2}).a; emit f(21);`,
		`let x = choose(false, {a: 1 / 0}, {a: 42}); emit x.a;`,
		`let x = {a: true}; emit x.a || (1 / 0 == 0);`,
		`let child = {x: true}; let parent = {a: child, b: child}; emit parent.b.x;`,
		`repeat 3 { let x = {a: "é"}; emit len(x.a); }`,
		`let x = {a: 2}; if x.a == 2 { emit x.a; } else { emit 0; }`,
		`emit count(ints(1, 2)); let x = {a: 42}; emit x.a;`,
		`fn f(x: int): int = x + 1; emit f(41);`,
		`let x = {a: {b: {c: {d: {e: {f: {g: {h: 42}}}}}}}}; emit x.a.b.c.d.e.f.g.h;`,
	} {
		for fuel := 1; fuel <= 64; fuel++ {
			equalNativeObjectBytecode(t, src, DefaultLimits(fuel), grant, 4096, 1<<20)
		}
	}
	got, err := runNativeObjectBytecode(context.Background(), `let x = {a: {b: 42}}; emit x.a.b;`, DefaultLimits(8), grant, 5, 19)
	if err != nil || got != (Result{Output: "42\n", Steps: 8}) {
		t.Fatal(got, err)
	}
}

func TestNativeObjectBytecodeBudgets(t *testing.T) {
	grant := Permissions{AllowEmit: true}
	for _, tc := range []struct {
		src string
		nodes, bytes int
	}{
		{`emit 7; let x = {a: {b: 42}}; emit x.a.b;`, 5, 19},
		{`emit 7; repeat 3 { let x = {a: "é"}; } emit 8;`, 6, 9},
		{`let child = {x: true}; let ref = child; let parent = {a: child, b: ref}; emit parent.b.x;`, 7, 8},
		{`let x = {}; emit 42;`, 1, 0},
	} {
		for nodes := max(0, tc.nodes-1); nodes <= tc.nodes+1; nodes++ {
			for bytes := max(0, tc.bytes-1); bytes <= tc.bytes+1; bytes++ {
				for _, fuel := range []int{1, 8, 18, 100} {
					equalNativeObjectBytecode(t, tc.src, DefaultLimits(fuel), grant, nodes, bytes)
				}
			}
		}
		// Independently establish success at exact limits, then failure with
		// one fewer node or byte, rather than comparing only two failures.
		l := DefaultLimits(100)
		r, err := runNativeObjectBytecode(context.Background(), tc.src, l, grant, tc.nodes, tc.bytes)
		if err != nil || r.Output == "" {
			t.Fatal(tc.src, r, err)
		}
		for _, b := range [][2]int{{tc.nodes-1, tc.bytes}, {tc.nodes, tc.bytes-1}} {
			if b[0] < 0 || b[1] < 0 {
				continue
			}
			r, err := runNativeObjectBytecode(context.Background(), tc.src, l, grant, b[0], b[1])
			if err == nil || r != (Result{}) || !strings.Contains(err.Error(), "cumulative object budget") {
				t.Fatal(tc.src, b, r, err)
			}
		}
	}
	for _, output := range []int{0, 2, 3, 5} {
		l := DefaultLimits(100)
		l.OutputBytes = output
		equalNativeObjectBytecode(t, `emit 7; let x = {a: 42}; emit x.a;`, l, grant, 10, 100)
	}
	for _, b := range [][2]int{{-1, 0}, {0, -1}, {4097, 0}, {0, (1<<20)+1}} {
		equalNativeObjectBytecode(t, "emit 7;", DefaultLimits(100), grant, b[0], b[1])
	}
}

func TestNativeObjectBytecodeRejections(t *testing.T) {
	grant := Permissions{AllowEmit: true}
	for _, src := range []string{
		`emit 7; let x = {a: 1}; emit x.missing;`,
		`emit 7; let x = {z: 1 / 0, a: 9223372036854775807 + 1};`,
		`emit 7; let x = {a: 9223372036854775807 + 1};`,
		`emit 7; let x = {a: "\xff"};`,
		`emit 7; let x = {a: false}; assert x.a;`,
		`emit 7; let x = {a: true}; emit x;`,
		`emit 7; let x = {a: 1}; assert x == x;`,
		`let x = {a: ints(1)};`,
		`if false { let x = {}; emit x.missing; }`,
	} {
		equalNativeObjectBytecode(t, src, DefaultLimits(100), grant, 100, 1000)
		r, err := runNativeObjectBytecode(context.Background(), src, DefaultLimits(100), grant, 100, 1000)
		if err == nil || r != (Result{}) {
			t.Fatal(src, r, err)
		}
	}
	for _, src := range []string{
		`let x = {a: true}; if x.a { emit 7; }`,
		`if false { emit 7; } let x = {};`,
		`fn denied() -> int { emit 7; return 1; } let x = {};`,
	} {
		equalNativeObjectBytecode(t, src, DefaultLimits(100), Permissions{}, 100, 1000)
		p, err := compileNativeObjectProgram(context.Background(), src, Permissions{})
		if p != nil || !errors.Is(err, ErrPermission) {
			t.Fatal(src, p, err)
		}
	}
	src := `let x = {a: 42}; emit x.a;`
	if p, err := Compile(src); p != nil || err == nil {
		t.Fatal("public compiler enabled")
	}
	if r, err := RunBytecode(src, 100); r != (Result{}) || err == nil {
		t.Fatal("public VM enabled")
	}
	if _, err := Check(src); err == nil {
		t.Fatal("public checker enabled")
	}
	// A private program's underlying legacy execution path has no budget
	// and must fail closed if it ever encounters a new opcode.
	p, err := compileNativeObjectProgram(context.Background(), src, grant)
	if err != nil {
		t.Fatal(err)
	}
	if r, err := p.program.Execute(100); r != (Result{}) || err == nil {
		t.Fatal("legacy execution accepted private opcode", r, err)
	}
}

func TestNativeObjectBytecodeCancellation(t *testing.T) {
	src := `emit 7; repeat 100 { let x = {a: {b: 42}}; assert x.a.b == 42; } emit 8;`
	grant := Permissions{AllowEmit: true}
	l := DefaultLimits(MaxSteps)
	p, err := compileNativeObjectProgram(context.Background(), src, grant)
	if err != nil {
		t.Fatal(err)
	}
	runs := []func(context.Context) (Result, error){
		func(ctx context.Context) (Result, error) {
			return runNativeObjectProgram(ctx, src, l, grant, 4096, 1<<20)
		},
		func(ctx context.Context) (Result, error) {
			return runNativeObjectBytecode(ctx, src, l, grant, 4096, 1<<20)
		},
		func(ctx context.Context) (Result, error) {
			return p.execute(ctx, l, 4096, 1<<20)
		},
	}
	for i, run := range runs {
		want, err := runs[0](context.Background())
		got, err2 := run(context.Background())
		if err != nil || err2 != nil || got != want || got.Output != "7\n8\n" {
			t.Fatal(i, got, err2, want, err)
		}
		for _, n := range []int64{1, 2, 3, 8, 12, 20, 100, 500} {
			ctx := newPollingContext(n)
			r, err := run(ctx)
			ctx.cancel()
			if r != (Result{}) || !errors.Is(err, context.Canceled) {
				t.Fatal(i, n, r, err)
			}
		}
		ctx, cancel := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
		r, err := run(ctx)
		cancel()
		if r != (Result{}) || !errors.Is(err, context.DeadlineExceeded) {
			t.Fatal(i, r, err)
		}
		if r, err := run(nil); r != (Result{}) || err == nil {
			t.Fatal(i, r, err)
		}
	}
}

func TestNativeObjectBytecodeConcurrentReuse(t *testing.T) {
	p, err := compileNativeObjectProgram(context.Background(), `let x = {a: {b: 42}}; emit x.a.b;`, Permissions{AllowEmit: true})
	if err != nil {
		t.Fatal(err)
	}
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 10; j++ {
				r, err := p.execute(context.Background(), DefaultLimits(8), 5, 19)
				if err != nil || r != (Result{Output: "42\n", Steps: 8}) {
					t.Error(r, err)
				}
				r, err = p.execute(context.Background(), DefaultLimits(8), 4, 19)
				if err == nil || r != (Result{}) {
					t.Error("budget state leaked", r, err)
				}
			}
		}()
	}
	wg.Wait()
}

func TestNativeObjectBytecodeGenerated(t *testing.T) {
	r := rand.New(rand.NewSource(312))
	for i := 0; i < 300; i++ {
		a, b := r.Intn(100)-50, r.Intn(100)-50
		op := []string{"+", "-", "*", "/", "%"}[r.Intn(5)]
		src := fmt.Sprintf("let x = {a: {v: %d}, b: %d}; let y = {n: x.a.v %s x.b}; emit y.n;", a, b, op)
		equalNativeObjectBytecode(t, src, DefaultLimits(100), Permissions{AllowEmit: true}, 32, 256)
		equalNativeObjectBytecode(t, src, DefaultLimits(1+r.Intn(32)), Permissions{AllowEmit: true}, r.Intn(32), r.Intn(256))
	}
}

func FuzzNativeObjectBytecode(f *testing.F) {
	for _, src := range []string{
		`let x = {a: {b: 42}}; emit x.a.b;`,
		`let x = choose(true, {a: 1}, {a: 2}); emit x.a;`,
		`emit 7; repeat 3 { let x = {a: "é"}; }`,
		`let x = {a: 1 / 0};`,
		`let x = {a: "\xff"};`,
	} {
		f.Add(src, uint8(100), uint8(64), uint16(1024))
	}
	f.Fuzz(func(t *testing.T, src string, fuel, nodes uint8, bytes uint16) {
		equalNativeObjectBytecode(t, src, DefaultLimits(1+int(fuel)), Permissions{AllowEmit: true}, int(nodes), int(bytes))
	})
}
