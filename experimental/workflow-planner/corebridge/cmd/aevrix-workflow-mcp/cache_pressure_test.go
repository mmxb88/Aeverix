package main

import (
	"reflect"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func TestCachePressureTransitions(t *testing.T) {
	for _, ceiling := range []int{0, 1, 4, 8, 16} {
		c := cachePressure{ceiling: ceiling}
		for i, tc := range []struct {
			sample core.ResourceSample
			want   int
		}{
			{headroom(128), 0}, {headroom(128), 0}, {headroom(128), ceiling},
			{headroom(127), min(ceiling, 4)}, {headroom(63), 0},
			{headroom(128), 0}, {headroom(128), 0}, {core.ResourceSample{}, 0},
			{headroom(64), 0}, {headroom(64), 0}, {headroom(64), min(ceiling, 4)},
			{headroom(128), min(ceiling, 4)}, {headroom(128), min(ceiling, 4)}, {headroom(128), ceiling},
			{core.ResourceSample{Headroom: 1 << 40}, 0},
		} {
			if got := c.observe(tc.sample); got != tc.want {
				t.Fatal(ceiling, i, got, tc.want)
			}
		}
	}
}

func headroom(mib uint64) core.ResourceSample {
	return core.ResourceSample{CPUs: 4, MemoryKnown: true, Headroom: mib << 20}
}

func TestCachePressureSession(t *testing.T) {
	p := workflow.Policy{Workers: 1, Fuel: 100, OutputBytes: 100, AllowEmit: true}
	var c core.BoundCache
	if err := c.SetMaxEntries(0); err != nil {
		t.Fatal(err)
	}
	calls := 0
	level := headroom(256)
	s := &session{policy: p, boundCache: &c, cachePressure: &cachePressure{ceiling: 8}, cacheSample: func() core.ResourceSample { calls++; return level }, initialized: true, ready: true}
	plain := &session{policy: p, initialized: true, ready: true}
	q := []byte(`{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"aevrix_typedflow","arguments":{"tasks":[{"id":"a","code":"emit 42;","fuel":100,"depends_on":[],"output_type":"int","bindings":[]}]}}}`)
	for i := 0; i < 3; i++ {
		got, want := s.handle(q), plain.handle(q)
		if !reflect.DeepEqual(got, want) || got.Result.(map[string]any)["isError"] != false {
			t.Fatal(got, want)
		}
		if i < 2 && c.Stats().Entries != 0 {
			t.Fatal(c.Stats())
		}
	}
	if calls != 3 || c.Stats().Entries != 1 || s.cachePressure.current != 8 {
		t.Fatal(calls, c.Stats(), s.cachePressure)
	}
	level = headroom(32)
	if got, want := s.handle(q), plain.handle(q); !reflect.DeepEqual(got, want) || c.Stats().Entries != 0 {
		t.Fatal(got, want, c.Stats())
	}
	s.policy.AllowEmit = false
	got := s.handle(q)
	if got.Result.(map[string]any)["isError"] != true || calls != 4 || c.Stats().Entries != 0 {
		t.Fatal(got, calls, c.Stats())
	}
}

func TestCachePressureSharedSample(t *testing.T) {
	var c core.BoundCache
	if err := c.SetMaxEntries(0); err != nil {
		t.Fatal(err)
	}
	calls := 0
	s := &session{policy: workflow.Policy{Workers: 4, Fuel: 100, OutputBytes: 100, AllowEmit: true}, boundCache: &c, cachePressure: &cachePressure{ceiling: 16}, resourceSample: func() core.ResourceSample { calls++; return headroom(96) }, cacheSample: func() core.ResourceSample { t.Fatal("duplicate observation"); return core.ResourceSample{} }}
	for i := 0; i < 3; i++ {
		p := s.policyForBoundCall()
		if p.Workers != 2 || p.Fuel != 100 || !p.AllowEmit || p.OutputBytes != 100 {
			t.Fatal(p)
		}
	}
	if calls != 3 || s.cachePressure.current != 4 || s.policy.Workers != 4 {
		t.Fatal(calls, s.cachePressure, s.policy)
	}
}
