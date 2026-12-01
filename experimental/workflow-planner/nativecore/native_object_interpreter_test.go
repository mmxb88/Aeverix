package core

import (
	"context"
	"errors"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestNativeObjectInterpreterNested(t *testing.T) {
	src := `let x = {a: {b: 42}}; emit x.a.b;`
	// Child: 2 nodes/9 bytes. Parent: 3 nodes/10 bytes.
	// let, two objects, literal, emit, two selectors, identifier = 8 ticks.
	got, err := runNativeObjectProgram(context.Background(), src, DefaultLimits(8), Permissions{AllowEmit: true}, 5, 19)
	if err != nil || got != (Result{Output: "42\n", Steps: 8}) {
		t.Fatal(got, err)
	}
	src = `
fn double(x: int): int = x * 2;
let order = {invoice: {amount: 21, currency: "CAD"}, approved: true};
let alias = order.invoice;
assert order.approved;
let selected = choose(false, {amount: 1 / 0}, {amount: alias.amount});
emit double(selected.amount);
emit alias.currency;
emit order.approved;
`
	got, err = runNativeObjectProgram(context.Background(), src, DefaultLimits(100), Permissions{AllowEmit: true}, 100, 1000)
	if err != nil || got.Output != "42\nCAD\ntrue\n" {
		t.Fatal(got, err)
	}
	// Existing scalar-only program uses exactly the same fuel and output.
	scalar := `fn f(x: int): int = x * 2; let n = 21; emit f(n); emit count(ints(1, 2));`
	want, err := Run(scalar, 100)
	if err != nil {
		t.Fatal(err)
	}
	got, err = runNativeObjectProgram(context.Background(), scalar, DefaultLimits(100), Permissions{AllowEmit: true}, 0, 0)
	if err != nil || got != want {
		t.Fatal(got, want, err)
	}
}

func TestNativeObjectInterpreterBudgets(t *testing.T) {
	grant := Permissions{AllowEmit: true}
	ctx := context.Background()
	src := `emit 7; let x = {a: {b: 42}}; emit x.a.b;`
	for _, tc := range []struct {
		name string
		fuel, nodes, bytes, output int
		reason string
	}{
		{"nodes", 100, 4, 19, 100, "cumulative object budget"},
		{"bytes", 100, 5, 18, 100, "cumulative object budget"},
		{"fuel", 9, 5, 19, 100, "instruction budget"},
		{"output", 100, 5, 19, 2, "output limit"},
		{"invalid nodes", 100, -1, 19, 100, "invalid cumulative object budget"},
		{"invalid bytes", 100, 5, maxObjectExecutionBytes+1, 100, "invalid cumulative object budget"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			limits := DefaultLimits(tc.fuel)
			limits.OutputBytes = tc.output
			got, err := runNativeObjectProgram(ctx, src, limits, grant, tc.nodes, tc.bytes)
			if err == nil || got != (Result{}) || !strings.Contains(err.Error(), tc.reason) {
				t.Fatal(got, err)
			}
		})
	}
	// A fresh budget is required for each run; no refunds across loop iterations.
	loop := `emit 7; repeat 3 { let x = {a: "é"}; } emit 8;`
	for i := 0; i < 2; i++ {
		got, err := runNativeObjectProgram(ctx, loop, DefaultLimits(18), grant, 6, 9)
		if err != nil || got != (Result{Output: "7\n8\n", Steps: 18}) {
			t.Fatal(got, err)
		}
	}
	for _, b := range [][2]int{{5, 9}, {6, 8}} {
		got, err := runNativeObjectProgram(ctx, loop, DefaultLimits(100), grant, b[0], b[1])
		if err == nil || got != (Result{}) || !strings.Contains(err.Error(), "cumulative object budget") {
			t.Fatal(got, err)
		}
	}
	// Two aliases in a new parent count the child twice. Reading and aliasing
	// an existing handle does not construct another object.
	alias := `let child = {x: true}; let ref = child; let parent = {a: child, b: ref}; emit parent.b.x;`
	got, err := runNativeObjectProgram(ctx, alias, DefaultLimits(100), grant, 7, 8)
	if err != nil || got.Output != "true\n" {
		t.Fatal(got, err)
	}
	for _, b := range [][2]int{{6, 8}, {7, 7}} {
		got, err := runNativeObjectProgram(ctx, alias, DefaultLimits(100), grant, b[0], b[1])
		if err == nil || got != (Result{}) || !strings.Contains(err.Error(), "cumulative object budget") {
			t.Fatal(got, err)
		}
	}
	// Empty objects cost one node and zero logical bytes.
	got, err = runNativeObjectProgram(ctx, "let x = {}; let y = x;", DefaultLimits(10), Permissions{}, 1, 0)
	if err != nil || got.Output != "" || got.Steps != 4 {
		t.Fatal(got, err)
	}
}

func TestNativeObjectInterpreterAtomicFailure(t *testing.T) {
	cases := []struct{ src, reason string }{
		{`emit 7; let x = {a: 1}; emit x.missing;`, "unknown object field"},
		{`emit 7; let x = {a: 1 / 0};`, "division by zero"},
		{`emit 7; let x = {a: 9223372036854775807 + 1};`, "integer overflow"},
		{`emit 7; let x = {a: "\xff"};`, "invalid object string"},
		{`emit 7; let x = {a: false}; assert x.a;`, "assertion failed"},
		{`emit 7; let x = {a: true}; emit x;`, "object output not supported"},
		{`emit 7; let x = {a: 1}; assert x == x;`, "unsupported expression"},
	}
	for _, tc := range cases {
		got, err := runNativeObjectProgram(context.Background(), tc.src, DefaultLimits(100), Permissions{AllowEmit: true}, 100, 1000)
		if err == nil || got != (Result{}) || !strings.Contains(err.Error(), tc.reason) {
			t.Fatal(tc.src, got, err)
		}
	}
	for _, src := range []string{
		`let x = {a: true}; if x.a { emit 7; }`,
		`if false { emit 7; } let x = {};`,
		`fn unused(): int = 1; fn denied() -> int { emit 7; return 1; } let x = {};`,
	} {
		got, err := runNativeObjectProgram(context.Background(), src, DefaultLimits(100), Permissions{}, 100, 1000)
		if !errors.Is(err, ErrPermission) || got != (Result{}) {
			t.Fatal(src, got, err)
		}
	}
	src := `let x = {a: 42}; emit x.a;`
	if _, err := Check(src); err == nil {
		t.Fatal("public checker enabled")
	}
	if _, err := Compile(src); err == nil {
		t.Fatal("public compiler enabled")
	}
	if got, err := Run(src, 100); err == nil || got != (Result{}) {
		t.Fatal("public interpreter enabled", got, err)
	}
}

func TestNativeObjectInterpreterCancellation(t *testing.T) {
	src := `emit 7; repeat 100 { let x = {a: {b: 42}}; assert x.a.b == 42; } emit 8;`
	run := func(ctx context.Context) (Result, error) {
		return runNativeObjectProgram(ctx, src, DefaultLimits(MaxSteps), Permissions{AllowEmit: true}, maxObjectExecutionNodes, maxObjectExecutionBytes)
	}
	if got, err := run(context.Background()); err != nil || got.Output != "7\n8\n" {
		t.Fatal(got, err)
	}
	for _, n := range []int64{1, 2, 3, 8, 12, 20, 100, 500} {
		ctx := newPollingContext(n)
		got, err := run(ctx)
		ctx.cancel()
		if !errors.Is(err, context.Canceled) || got != (Result{}) {
			t.Fatal(n, got, err)
		}
	}
	ctx, cancel := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
	defer cancel()
	if got, err := run(ctx); !errors.Is(err, context.DeadlineExceeded) || got != (Result{}) {
		t.Fatal(got, err)
	}
	if got, err := run(nil); err == nil || got != (Result{}) {
		t.Fatal(got, err)
	}
}

func TestNativeObjectInterpreterConcurrentIsolation(t *testing.T) {
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			src := `let x = {a: {b: 42}}; emit x.a.b;`
			got, err := runNativeObjectProgram(context.Background(), src, DefaultLimits(8), Permissions{AllowEmit: true}, 5, 19)
			if err != nil || got != (Result{Output: "42\n", Steps: 8}) {
				t.Error(got, err)
			}
		}()
	}
	wg.Wait()
}

func FuzzNativeObjectInterpreter(f *testing.F) {
	for _, src := range []string{
		`let x = {a: {b: 42}}; emit x.a.b;`,
		`emit 7; repeat 100 { let x = {a: "é"}; }`,
		`let x = {a: 1 / 0};`,
		`let x = {}; emit x.a;`,
		`let x = {a: "\xff"};`,
	} {
		f.Add(src)
	}
	f.Fuzz(func(t *testing.T, src string) {
		run := func() (Result, error) {
			return runNativeObjectProgram(context.Background(), src, DefaultLimits(100), Permissions{AllowEmit: true}, 64, 1024)
		}
		a, err := run()
		if err != nil {
			if a != (Result{}) {
				t.Fatal("partial result", a, err)
			}
			return
		}
		b, err := run()
		if err != nil || a != b || a.Steps > 100 || len(a.Output) > MaxBytes {
			t.Fatal("nondeterministic or unbounded result", a, b, err)
		}
	})
}
