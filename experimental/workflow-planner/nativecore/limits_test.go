package core

import (
	"context"
	"flag"
	"strings"
	"testing"
)

func TestResourceLimits(t *testing.T) {
	cases := []struct {
		src      string
		limits   Limits
		out, err string
	}{
		{`emit 42;`, Limits{100, 3, 0}, "42\n", ""},
		{`emit 42;`, Limits{100, 2, 0}, "", "output limit"},
		{`emit 1;`, Limits{100, 0, 0}, "", "output limit"},
		{`let xs=ints();`, Limits{100, 0, 0}, "", ""},
		{`let xs=ints(1);`, Limits{100, 0, 0}, "", "list element budget exhausted"},
		{`emit 1; repeat 2 {let xs=ints(1,2);}`, Limits{100, 10, 3}, "", "list element budget exhausted"},
		{`emit 1; repeat 2 {let xs=ints(1,2);}`, Limits{100, 10, 4}, "1\n", ""},
		{`fn f():ints=ints(1,2); let x=f(); let y=f();`, Limits{100, 0, 3}, "", "list element budget exhausted"},
		{`let x=ints(1,2); let y=x; emit count(y);`, Limits{100, 2, 2}, "2\n", ""},
		{`emit choose(true,1,count(ints(1)));`, Limits{100, 2, 0}, "1\n", ""},
		{`emit 1; emit 2;`, Limits{100, 3, 0}, "", "output limit"},
		{`repeat 100 {emit 1;}`, Limits{10, 1000, 4096}, "", "instruction budget exhausted"},
		{`let x=1;`, Limits{0, 0, 0}, "", "invalid budget"},
		{`let x=1;`, Limits{10001, 0, 0}, "", "invalid budget"},
		{`let x=1;`, Limits{100, -1, 0}, "", "invalid output budget"},
		{`let x=1;`, Limits{100, MaxHostOutputBytes + 1, 0}, "", "invalid output budget"},
		{`let x=1;`, Limits{100, 0, -1}, "", "invalid list budget"},
		{`let x=1;`, Limits{100, 0, 4097}, "", "invalid list budget"},
		{`let x="` + strings.Repeat("a", 32767) + `"; repeat 8 {emit x;}`, Limits{100, 262144, 0}, strings.Repeat(strings.Repeat("a", 32767)+"\n", 8), ""},
		{`let x="` + strings.Repeat("a", 32767) + `"; repeat 8 {emit x;}`, Limits{100, 262143, 0}, "", "output limit"},
	}
	var cache Cache
	for i, c := range cases {
		a, e := RunWithLimits(c.src, c.limits)
		msg := ""
		if e != nil {
			msg = e.Error()
		}
		if msg != c.err || a.Output != c.out || e != nil && a != (Result{}) {
			t.Fatalf("reference case %d: %q %v", i, a.Output, e)
		}
		for _, f := range []func(string, Limits) (Result, error){RunBytecodeWithLimits, cache.RunWithLimits} {
			b, e := f(c.src, c.limits)
			msg = ""
			if e != nil {
				msg = e.Error()
			}
			if b != a || msg != c.err {
				t.Fatalf("parity case %d: %v", i, e)
			}
		}
	}
}
func TestLimitFlags(t *testing.T) {
	for _, c := range []struct {
		args  []string
		valid bool
		fuel  int
	}{
		{nil, true, 10000}, {[]string{"-fuel=5000", "-output-bytes=262144", "-list-elements=2048"}, true, 5000}, {[]string{"-budget=20"}, true, 20}, {[]string{"-fuel=20", "-budget=20"}, true, 20}, {[]string{"-fuel=20", "-budget=21"}, false, 0}, {[]string{"-list-elements=-1"}, false, 0}, {[]string{"-output-bytes=262145"}, false, 0},
	} {
		fs := flag.NewFlagSet("test", flag.ContinueOnError)
		f := BindLimits(fs)
		if e := fs.Parse(c.args); e != nil {
			t.Fatal(e)
		}
		l, e := f.Resolve()
		if (e == nil) != c.valid || c.valid && l.Fuel != c.fuel {
			t.Fatalf("%v: %+v %v", c.args, l, e)
		}
	}
}
func TestBatchLimits(t *testing.T) {
	s, e := NewScheduler(2)
	if e != nil {
		t.Fatal(e)
	}
	defer s.Close()
	ctx := context.Background()
	jobs := []LimitedJob{{`emit 42;`, Limits{100, 2, 0}}, {`emit 42;`, Limits{100, 3, 0}}, {`emit count(ints(1));`, Limits{100, 3, 0}}, {`emit count(ints(1));`, Limits{100, 3, 1}}}
	for i := 0; i < 20; i++ {
		r, e := s.RunBatchWithLimits(ctx, jobs)
		if e != nil || len(r) != 4 || r[0].Err == nil || r[0].Result != (Result{}) || r[1].Result.Output != "42\n" || r[2].Err == nil || r[3].Result.Output != "1\n" {
			t.Fatal(r, e)
		}
	}
	before := s.Stats()
	if _, e = s.RunBatchWithLimits(ctx, []LimitedJob{{`emit 1;`, Limits{100, 65537, 0}}}); e == nil || s.Stats() != before {
		t.Fatal("invalid job admitted")
	}
}
