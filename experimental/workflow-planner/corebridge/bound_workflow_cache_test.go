package corebridge

import (
	"context"
	"fmt"
	"reflect"
	"sync"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func cacheFixture(n int) ([]DataProgram, []RecordProgram, workflow.Policy) {
	first := workflow.Program{Task: workflow.Task{ID: "source", Fuel: 100}, Code: fmt.Sprintf("emit %d;", n)}
	second := workflow.Program{Task: workflow.Task{ID: "sink", Fuel: 100, DependsOn: []string{"source"}}, Code: "emit input_x * 7;"}
	return []DataProgram{{Program: first, OutputType: "int"}, {Program: second, OutputType: "int", Bindings: []Binding{{Name: "input_x", From: "source"}}}}, []RecordProgram{{Program: first, Fields: []Field{{"value", "int"}}}, {Program: second, Fields: []Field{{"value", "int"}}, Bindings: []FieldBinding{{"input_x", "source", "value"}}}}, workflow.Policy{Workers: 2, Fuel: 200, OutputBytes: 100, AllowEmit: true}
}

func TestWorkflowBoundCacheParity(t *testing.T) {
	var c core.BoundCache
	for i := 6; i < 10; i++ {
		typed, records, p := cacheFixture(i)
		ctx := WithBoundWorkflowCache(context.Background(), &c)
		want, e := ExecuteTyped(context.Background(), typed, p)
		got, err := ExecuteTyped(ctx, typed, p)
		if e != nil || err != nil || !reflect.DeepEqual(got, want) || got.Values["sink"].Int == nil || *got.Values["sink"].Int != fmt.Sprint(i*7) {
			t.Fatal(e, err, got)
		}
		before := c.Stats()
		rwant, e := ExecuteRecords(context.Background(), records, p)
		rgot, err := ExecuteRecords(ctx, records, p)
		if e != nil || err != nil || !reflect.DeepEqual(rgot, rwant) || c.Stats() != before {
			t.Fatal(e, err, rgot, c.Stats(), before)
		}
	}
	if c.Stats().Entries != 5 {
		t.Fatal(c.Stats())
	}
}

func TestWorkflowBoundCacheRestrictions(t *testing.T) {
	var c core.BoundCache
	typed, records, p := cacheFixture(6)
	ctx := WithBoundWorkflowCache(context.Background(), &c)
	if _, e := ExecuteTyped(ctx, typed, p); e != nil {
		t.Fatal(e)
	}
	p.AllowEmit = false
	if got, e := ExecuteTyped(ctx, typed, p); e == nil || got.Values != nil {
		t.Fatal(e, got)
	}
	if got, e := ExecuteRecords(ctx, records, p); e == nil || got.Records != nil {
		t.Fatal(e, got)
	}
	p.AllowEmit = true
	p.OutputBytes = 2
	if got, e := ExecuteTyped(ctx, typed, p); e == nil || got.Values != nil {
		t.Fatal(e, got)
	}
	if got, e := ExecuteRecords(ctx, records, p); e == nil || got.Records != nil {
		t.Fatal(e, got)
	}
	p.OutputBytes = 100
	typed[1].Fuel = 1
	records[1].Fuel = 1
	if got, e := ExecuteTyped(ctx, typed, p); e == nil || got.Values != nil {
		t.Fatal(e, got)
	}
	if got, e := ExecuteRecords(ctx, records, p); e == nil || got.Records != nil {
		t.Fatal(e, got)
	}
	cancelled, cancel := context.WithCancel(ctx)
	cancel()
	if got, e := ExecuteTyped(cancelled, typed, p); e == nil || got.Values != nil {
		t.Fatal(e, got)
	}
	if got, e := ExecuteRecords(cancelled, records, p); e == nil || got.Records != nil {
		t.Fatal(e, got)
	}
	if c.Stats().Entries != 2 {
		t.Fatal(c.Stats())
	}
}

func TestWorkflowBoundCacheConcurrencyAndOptOut(t *testing.T) {
	var c core.BoundCache
	ctx := WithBoundWorkflowCache(context.Background(), &c)
	var wg sync.WaitGroup
	for i := 0; i < 64; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			typed, records, p := cacheFixture(6)
			got, e := ExecuteTyped(ctx, typed, p)
			if e != nil || got.Values["sink"].Int == nil || *got.Values["sink"].Int != "42" {
				t.Error(e, got)
			}
			r, e := ExecuteRecords(ctx, records, p)
			if e != nil || r.Records["sink"]["value"].Int == nil || *r.Records["sink"]["value"].Int != "42" {
				t.Error(e, r)
			}
		}()
	}
	wg.Wait()
	before := c.Stats()
	if before.Entries != 2 {
		t.Fatal(before)
	}
	typed, records, p := cacheFixture(11)
	ctx = WithBoundWorkflowCache(ctx, nil)
	if _, e := ExecuteTyped(ctx, typed, p); e != nil {
		t.Fatal(e)
	}
	if _, e := ExecuteRecords(ctx, records, p); e != nil {
		t.Fatal(e)
	}
	if c.Stats() != before || WithBoundWorkflowCache(nil, &c) != nil {
		t.Fatal(c.Stats(), before)
	}
}

func BenchmarkWorkflowBoundCache(b *testing.B) {
	typed, records, p := cacheFixture(6)
	for _, record := range []bool{false, true} {
		for _, cached := range []bool{false, true} {
			name := "typed"
			if record {
				name = "record"
			}
			if cached {
				name += "_cached"
			} else {
				name += "_fresh"
			}
			b.Run(name, func(b *testing.B) {
				var c core.BoundCache
				ctx := context.Background()
				if cached {
					ctx = WithBoundWorkflowCache(ctx, &c)
				}
				run := func() {
					if record {
						r, e := ExecuteRecords(ctx, records, p)
						if e != nil || r.Records["sink"]["value"].Int == nil || *r.Records["sink"]["value"].Int != "42" {
							b.Fatal(e, r)
						}
					} else {
						r, e := ExecuteTyped(ctx, typed, p)
						if e != nil || r.Values["sink"].Int == nil || *r.Values["sink"].Int != "42" {
							b.Fatal(e, r)
						}
					}
				}
				run()
				b.ReportAllocs()
				b.ResetTimer()
				for i := 0; i < b.N; i++ {
					run()
				}
			})
		}
	}
}
