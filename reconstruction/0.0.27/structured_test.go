package core

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"reflect"
	"strings"
	"sync"
	"testing"
	"time"
)

func structured(src, engine string, fuel int, allow bool) (StructuredReport, error) {
	return RunStructuredContext(context.Background(), src, DefaultLimits(fuel), Permissions{AllowEmit: allow}, engine)
}
func TestStructuredExact(t *testing.T) {
	src := `emit 9223372036854775807; emit -9223372036854775807-1; emit true; emit false; emit ""; emit "é\n"; emit "\xff"; emit ints(); emit ints(0,-1,9007199254740993);`
	want := `[{"type":"int","int":"9223372036854775807"},{"type":"int","int":"-9223372036854775808"},{"type":"bool","bool":true},{"type":"bool","bool":false},{"type":"string","string":""},{"type":"string","string":"é\n"},{"type":"string","string_base64":"/w=="},{"type":"ints","ints":[]},{"type":"ints","ints":["0","-1","9007199254740993"]}]`
	for _, eng := range []string{"reference", "bytecode"} {
		r, e := structured(src, eng, MaxSteps, true)
		if e != nil || r.Values == nil {
			t.Fatal(r, e)
		}
		b, _ := json.Marshal(r.Values)
		if string(b) != want {
			t.Fatalf("%s: %s", eng, b)
		}
		r, e = structured("let x=1;", eng, MaxSteps, false)
		b, _ = json.Marshal(r.Values)
		if e != nil || string(b) != "[]" {
			t.Fatal(string(b), e)
		}
	}
}
func textFromValues(t *testing.T, v []Value) string {
	t.Helper()
	var b strings.Builder
	for _, x := range v {
		switch x.Type {
		case "int":
			b.WriteString(*x.Int)
		case "bool":
			if *x.Bool {
				b.WriteString("true")
			} else {
				b.WriteString("false")
			}
		case "string":
			if x.String != nil {
				b.WriteString(*x.String)
			} else {
				raw, e := base64.StdEncoding.DecodeString(*x.StringBase64)
				if e != nil {
					t.Fatal(e)
				}
				b.Write(raw)
			}
		case "ints":
			b.WriteString("[" + strings.Join(*x.Ints, ", ") + "]")
		default:
			t.Fatal(x.Type)
		}
		b.WriteByte('\n')
	}
	return b.String()
}
func TestStructuredParity(t *testing.T) {
	cases := []string{"", `emit 1;`, `emit "1"; emit 1; emit true; emit "true";`, `emit "a\nb"; emit "\xff";`, `let a=ints(1,2); repeat 4 { emit a; }`, `fn f(n:int):int=choose(n<2,1,n*f(n-1)); emit f(6);`, `fn f(a:ints)->ints { emit a; return a; } emit f(ints(2,3));`, `emit choose(true,42,1/0);`, `emit false && (1/0==0);`, `if false {emit 1/0;} else {emit false;}`, `emit "secret"; assert false;`, `emit 1/0;`, `emit 9223372036854775807+1;`, `emit at(ints(),0);`, `repeat 10000 {emit 1;}`, `repeat 10000 {}`, `emit 1 + ;`, `emit missing;`, `emit ints();`, `let xs=ints(3); emit count(xs); emit at(xs,0);`}
	for _, src := range cases {
		for _, fuel := range []int{1, 2, 3, 7, 25, 100, MaxSteps} {
			a, ea := structured(src, "reference", fuel, true)
			b, eb := structured(src, "bytecode", fuel, true)
			raw, er := Run(src, fuel)
			if !reflect.DeepEqual(a, b) || (ea == nil) != (eb == nil) || (ea == nil) != (er == nil) {
				t.Fatalf("%q fuel %d: %v %v %v", src, fuel, ea, eb, er)
			}
			if ea != nil {
				j, _ := json.Marshal(a)
				if a.Values != nil || a.Steps != 0 || strings.Contains(string(j), "secret") || strings.Contains(string(j), `"values"`) {
					t.Fatal(string(j))
				}
			} else if a.Values == nil || a.Steps != raw.Steps || textFromValues(t, *a.Values) != raw.Output {
				t.Fatal(src)
			}
		}
	}
}
func TestStructuredLimitsPermissions(t *testing.T) {
	for _, eng := range []string{"reference", "bytecode"} {
		cases := []struct {
			src    string
			limits Limits
			allow  bool
			code   string
		}{{`if false {emit 1;}`, DefaultLimits(MaxSteps), false, "permission_denied"}, {`emit 42;`, Limits{100, 2, 0}, true, "execution_failed"}, {`emit ints(1);`, Limits{100, 100, 0}, true, "execution_failed"}, {`emit 1;`, Limits{0, 100, 0}, true, "invalid_limits"}, {strings.Repeat(" ", MaxBytes+1), DefaultLimits(MaxSteps), true, "invalid_source"}}
		for _, x := range cases {
			r, e := RunStructuredContext(context.Background(), x.src, x.limits, Permissions{AllowEmit: x.allow}, eng)
			if e == nil || r.Error != x.code || r.Values != nil {
				t.Fatal(r, e)
			}
		}
		ctx, cancel := context.WithCancel(context.Background())
		cancel()
		r, e := RunStructuredContext(ctx, "emit 1;", DefaultLimits(MaxSteps), Permissions{true}, eng)
		if e == nil || r.Error != "canceled" || r.Values != nil {
			t.Fatal(r, e)
		}
		ctx2, cancel2 := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
		r, e = RunStructuredContext(ctx2, "emit 1;", DefaultLimits(MaxSteps), Permissions{true}, eng)
		cancel2()
		if e == nil || r.Error != "deadline_exceeded" || r.Values != nil {
			t.Fatal(r, e)
		}
		r, e = RunStructuredContext(context.Background(), "emit 42;", Limits{100, 3, 0}, Permissions{true}, eng)
		if e != nil || r.Values == nil {
			t.Fatal(r, e)
		}
	}
}
func TestStructuredConcurrentAndIndependent(t *testing.T) {
	src := `let x=ints(1,2); repeat 3 {emit x;} emit false;`
	want, e := structured(src, "reference", MaxSteps, true)
	if e != nil {
		t.Fatal(e)
	}
	var wg sync.WaitGroup
	for i := 0; i < 64; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			r, e := structured(src, "bytecode", MaxSteps, true)
			if e != nil || !reflect.DeepEqual(r, want) {
				t.Errorf("mismatch %v", e)
				return
			}
			(*(*r.Values)[0].Ints)[0] = "99"
			if (*(*r.Values)[1].Ints)[0] != "1" {
				t.Error("aliased list")
			}
		}()
	}
	wg.Wait()
	if (*(*want.Values)[0].Ints)[0] != "1" {
		t.Fatal("cross run alias")
	}
}
