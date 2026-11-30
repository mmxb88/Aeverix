package main

import (
	"strings"
	"testing"
	"time"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func TestResourceWindowFreshness(t *testing.T) {
	now := time.Unix(100, 0)
	calls := 0
	w := resourceWindow{interval: 10 * time.Millisecond, now: func() time.Time { return now }, sample: func() core.ResourceSample {
		calls++
		return headroom(uint64(calls))
	}}
	for i, tc := range []struct {
		delta time.Duration
		count int
	}{
		{0, 1}, {9 * time.Millisecond, 1}, {time.Millisecond, 2}, {-time.Millisecond, 3}, {11 * time.Millisecond, 4},
	} {
		now = now.Add(tc.delta)
		if got := w.read(); got != headroom(uint64(tc.count)) || calls != tc.count || w.sequence != uint64(tc.count) {
			t.Fatal(i, got, calls, w.sequence)
		}
	}
}

func TestResourceWindowSlowRead(t *testing.T) {
	now := time.Unix(100, 0)
	w := resourceWindow{interval: 10 * time.Millisecond, now: func() time.Time { return now }, sample: func() core.ResourceSample {
		now = now.Add(11 * time.Millisecond)
		return core.ResourceSample{}
	}}
	w.read()
	w.read()
	if w.sequence != 2 {
		t.Fatal(w.sequence)
	}
}

func TestResourceWindowDistinctRecovery(t *testing.T) {
	now := time.Unix(100, 0)
	level := headroom(256)
	w := &resourceWindow{interval: 10 * time.Millisecond, now: func() time.Time { return now }, sample: func() core.ResourceSample { return level }}
	var c core.BoundCache
	if err := c.SetMaxEntries(0); err != nil {
		t.Fatal(err)
	}
	p := workflow.Policy{Workers: 4, Fuel: 100, OutputBytes: 100, AllowEmit: true}
	s := &session{policy: p, resourceSample: w.read, cacheSample: w.read, cachePressure: &cachePressure{ceiling: 8}, boundCache: &c, resourceWindow: w}
	for i := 0; i < 64; i++ {
		if got := s.policyForBoundCall(); got != p || s.cachePressure.current != 0 || w.sequence != 1 || s.cachePressure.streak != 1 {
			t.Fatal(i, got, s.cachePressure, w.sequence)
		}
	}
	for i := 0; i < 2; i++ {
		now = now.Add(10 * time.Millisecond)
		s.policyForBoundCall()
	}
	if s.cachePressure.current != 8 || w.sequence != 3 {
		t.Fatal(s.cachePressure, w.sequence)
	}
	if _, err := c.Get("emit 42;", nil, core.Permissions{AllowEmit: true}); err != nil || c.Stats().Entries != 1 {
		t.Fatal(err, c.Stats())
	}
	level = core.ResourceSample{}
	now = now.Add(10 * time.Millisecond)
	got := s.policyForBoundCall()
	if got.Workers != 1 || got.Fuel != p.Fuel || got.OutputBytes != p.OutputBytes || !got.AllowEmit || c.Stats().Entries != 0 || s.cachePressure.current != 0 || w.sequence != 4 {
		t.Fatal(got, c.Stats(), s.cachePressure, w.sequence)
	}
}

func TestResourceWindowValidation(t *testing.T) {
	p := workflow.Policy{Workers: 1, Fuel: 100, OutputBytes: 100}
	for _, interval := range []time.Duration{-1, maxResourceWindow + 1, time.Millisecond} {
		if err := serveWithResourceWindow(strings.NewReader(""), &strings.Builder{}, p, nil, false, false, 16, nil, interval); err == nil {
			t.Fatal(interval)
		}
	}
	if err := serveWithResourceWindow(strings.NewReader(""), &strings.Builder{}, p, core.SystemResources, false, false, 16, nil, maxResourceWindow); err != nil {
		t.Fatal(err)
	}
}
