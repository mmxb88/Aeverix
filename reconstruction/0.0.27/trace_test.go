package core

import (
	"context"
	"encoding/json"
	"encoding/base64"
	"reflect"
	"strings"
	"sync"
	"testing"
)

func traced(t *testing.T, src, engine string, fuel int, allow bool) (TraceReport, error) {
	t.Helper()
	return RunTraceContext(context.Background(), src, DefaultLimits(fuel), Permissions{AllowEmit: allow}, engine)
}

func TestTraceExactCoordinates(t *testing.T) {
	src := "// comment\n  let x = 2;\n\temit x + 3;"
	want := []TraceEvent{
		{1, "let", 2, 3}, {2, "literal", 2, 11},
		{3, "emit", 3, 2}, {4, "binary", 3, 7},
		{5, "identifier", 3, 7}, {6, "literal", 3, 11},
	}
	for _, engine := range []string{"reference", "bytecode"} {
		r, err := traced(t, src, engine, MaxSteps, true)
		if err != nil || r.Status != "ok" || r.Output == nil || *r.Output != "5\n" || r.Steps != len(want) || !reflect.DeepEqual(r.Events, want) {
			t.Fatalf("%s: %+v %v", engine, r, err)
		}
	}
}

func TestTraceParityAndAtomicFailure(t *testing.T) {
	cases := []string{
		"", "emit 7;", "emit \"é\"; emit 2;",
		"fn f(n:int):int = choose(n<2,1,n*f(n-1)); emit f(5);",
		"let n = 2; repeat n { if true { emit 8; } else { emit 1/0; } }",
		"emit choose(true, 42, 1/0); emit false && (1/0 == 0);",
		"let xs = ints(1,2,3); emit at(xs,1); emit count(xs);",
		"emit \"private-value\"; assert false;", "emit 1/0;",
		"repeat 10000 {}", "emit 1 + ;", "fn f(a:int):int = a; emit f(false);",
	}
	for _, src := range cases {
		for _, fuel := range []int{1, 3, 9, 100, MaxSteps} {
			a, ea := traced(t, src, "reference", fuel, true)
			b, eb := traced(t, src, "bytecode", fuel, true)
			if (ea == nil) != (eb == nil) || !reflect.DeepEqual(a, b) {
				t.Fatalf("parity %q fuel %d: %v / %v (%+v / %+v)", src, fuel, ea, eb, a, b)
			}
			if a.Steps != len(a.Events) || a.Steps > fuel { t.Fatalf("bound: %+v", a) }
			for i, event := range a.Events {
				if event.Step != i+1 || event.Line < 1 || event.Column < 1 || event.Instruction == "" { t.Fatalf("invalid event: %+v", event) }
			}
			if ea != nil && a.Output != nil { t.Fatal("partial output") }
			if ea == nil {
				raw, err := Run(src, fuel)
				if err != nil || raw.Steps != a.Steps || a.Output == nil || *a.Output != raw.Output { t.Fatal("changed semantics") }
			}
		}
	}
	r, err := traced(t, "emit \"private-value\"; assert false;", "reference", MaxSteps, true)
	j, _ := json.Marshal(r)
	if err == nil || strings.Contains(string(j), "private-value") || strings.Contains(string(j), "\"output\"") { t.Fatalf("leak: %s", j) }
}

func TestTracePermissionCancellationAndConcurrency(t *testing.T) {
	for _, engine := range []string{"reference", "bytecode"} {
		r, err := traced(t, "if false { emit 1; }", engine, MaxSteps, false)
		if err == nil || r.Error != "permission_denied" || r.Steps != 0 || r.Output != nil { t.Fatalf("permission: %+v", r) }
		ctx, cancel := context.WithCancel(context.Background())
		cancel()
		r, err = RunTraceContext(ctx, "emit 1;", DefaultLimits(MaxSteps), Permissions{AllowEmit:true}, engine)
		if err == nil || r.Error != "canceled" || r.Steps != 0 || r.Output != nil { t.Fatalf("cancel: %+v", r) }
	}
	src := "repeat 3 { emit 2+3; }"
	want, err := traced(t, src, "reference", MaxSteps, true)
	if err != nil { t.Fatal(err) }
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			r, err := RunTraceContext(context.Background(), src, DefaultLimits(MaxSteps), Permissions{AllowEmit:true}, "bytecode")
			if err != nil || !reflect.DeepEqual(want,r) { t.Errorf("concurrent trace mismatch: %v", err) }
		}()
	}
	wg.Wait()
}

func TestTraceBinaryOutput(t *testing.T) {
	for _, engine := range []string{"reference", "bytecode"} {
		r, err := traced(t, `emit "\xff";`, engine, MaxSteps, true)
		if err != nil || r.Output != nil || r.OutputBase64 == nil { t.Fatalf("binary output: %+v %v", r, err) }
		b, err := base64.StdEncoding.DecodeString(*r.OutputBase64)
		if err != nil || !reflect.DeepEqual(b, []byte{255,10}) { t.Fatalf("binary bytes: %v %v", b, err) }
		r, err = traced(t, `emit "\xff"; assert false;`, engine, MaxSteps, true)
		if err == nil || r.Output != nil || r.OutputBase64 != nil { t.Fatal("partial binary output") }
	}
}
