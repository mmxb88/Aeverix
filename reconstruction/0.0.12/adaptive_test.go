package core

import (
	"context"
	"errors"
	"fmt"
	"path/filepath"
	"sync/atomic"
	"testing"
	"time"
)

func TestAdaptivePolicy(t *testing.T) {
	for _, v := range []struct {
		s    ResourceSample
		want int
	}{
		{ResourceSample{4, 0, false}, 1}, {ResourceSample{4, 0, true}, 1}, {ResourceSample{4, 63 << 20, true}, 1}, {ResourceSample{4, 64 << 20, true}, 1}, {ResourceSample{4, 96 << 20, true}, 2}, {ResourceSample{4, 128 << 20, true}, 3}, {ResourceSample{4, 160 << 20, true}, 4}, {ResourceSample{2, 1 << 40, true}, 2}, {ResourceSample{0, 1 << 40, true}, 1}, {ResourceSample{100, ^uint64(0), true}, 4},
	} {
		if n := AdaptiveWorkers(v.s); n != v.want {
			t.Fatal(v, n)
		}
	}
}
func TestResourceParsing(t *testing.T) {
	root := "/mock"
	nested := filepath.Join(root, "team")
	m := map[string]string{}
	for _, d := range []string{root, nested} {
		m[filepath.Join(d, "cpu.max")] = "max 100000"
		m[filepath.Join(d, "memory.current")] = "0"
		m[filepath.Join(d, "memory.max")] = "max"
		m[filepath.Join(d, "memory.high")] = "max"
	}
	m[filepath.Join(root, "cpu.max")] = "250000 100000"
	m[filepath.Join(root, "memory.max")] = fmt.Sprint(256 << 20)
	m[filepath.Join(root, "memory.current")] = fmt.Sprint(160 << 20)
	m[filepath.Join(nested, "memory.high")] = fmt.Sprint(192 << 20)
	m[filepath.Join(nested, "memory.current")] = fmt.Sprint(64 << 20)
	read := func(p string) (string, error) {
		if v, ok := m[p]; ok {
			return v, nil
		}
		return "", errors.New("missing")
	}
	want := ResourceSample{2, 96 << 20, true}
	if got := readResources(root, "/team", 4, read); got != want {
		t.Fatal(got, want)
	}
	m[filepath.Join(nested, "memory.current")] = fmt.Sprint(200 << 20)
	if got := readResources(root, "/team", 4, read); got.Headroom != 0 || AdaptiveWorkers(got) != 1 {
		t.Fatal(got)
	}
	delete(m, filepath.Join(nested, "memory.max"))
	if got := readResources(root, "/team", 4, read); got.MemoryKnown || AdaptiveWorkers(got) != 1 {
		t.Fatal(got)
	}
	for _, raw := range []string{"", "0 100000", "1 0", "-1 1", "max bad", "1 1 1"} {
		if _, e := cpuLimit(raw, 4); e == nil {
			t.Fatal(raw)
		}
	}
	for _, v := range []struct {
		raw  string
		want int
	}{{"50000 100000", 1}, {"399999 100000", 3}, {"max 100000", 4}, {"18446744073709551615 1", 4}} {
		if n, e := cpuLimit(v.raw, 4); e != nil || n != v.want {
			t.Fatal(v, n, e)
		}
	}
}
func awaitState(t *testing.T, f func() bool) {
	t.Helper()
	end := time.Now().Add(3 * time.Second)
	for !f() {
		if time.Now().After(end) {
			t.Fatal("state timeout")
		}
		time.Sleep(time.Millisecond)
	}
}
func TestAdaptiveResize(t *testing.T) {
	var head atomic.Uint64
	head.Store(96 << 20)
	s, _ := newAdaptiveScheduler(func() ResourceSample { return ResourceSample{4, head.Load(), true} }, 5*time.Millisecond)
	defer s.Close()
	if s.WorkerLimit() != 2 {
		t.Fatal(s.WorkerLimit())
	}
	s.cache.mu.Lock()
	locked := true
	defer func() {
		if locked {
			s.cache.mu.Unlock()
		}
	}()
	jobs := make([]BatchJob, 16)
	for i := range jobs {
		jobs[i] = BatchJob{"emit 42;", 100}
	}
	done := make(chan []BatchResult, 1)
	go func() {
		r, e := s.RunBatch(context.Background(), jobs)
		if e != nil {
			t.Error(e)
		}
		done <- r
	}()
	awaitState(t, func() bool { return s.Stats().Active == 2 })
	head.Store(160 << 20)
	awaitState(t, func() bool { return s.WorkerLimit() == 4 && s.Stats().Active == 4 })
	head.Store(40 << 20)
	awaitState(t, func() bool { return s.WorkerLimit() == 1 })
	if st := s.Stats(); st.Active != 4 || st.Dispatched != 4 || st.Queued != 12 {
		t.Fatal(st)
	}
	s.cache.mu.Unlock()
	locked = false
	select {
	case rows := <-done:
		if len(rows) != 16 {
			t.Fatal(len(rows))
		}
		for i, r := range rows {
			if r.Err != nil || r.Result.Output != "42\n" || r.Sequence != uint64(i+1) || r.Dispatch != r.Sequence {
				t.Fatal(r)
			}
		}
	case <-time.After(3 * time.Second):
		t.Fatal("drain timeout")
	}
	if s.WorkerLimit() != 1 || s.Stats() != (SchedulerStats{Dispatched: 16}) {
		t.Fatal(s.Stats())
	}
	s.Close()
	if !errors.Is(s.SetWorkerLimit(2), ErrSchedulerClosed) {
		t.Fatal("closed limit")
	}
}
func TestFixedLimit(t *testing.T) {
	s, _ := NewScheduler(2)
	defer s.Close()
	for _, n := range []int{0, 3} {
		if s.SetWorkerLimit(n) == nil {
			t.Fatal(n)
		}
	}
	if e := s.SetWorkerLimit(1); e != nil || s.WorkerLimit() != 1 {
		t.Fatal(e)
	}
}
func TestSystemResourceProbe(t *testing.T) {
	s := SystemResources()
	n := AdaptiveWorkers(s)
	if n < 1 || n > 4 {
		t.Fatal(n)
	}
	t.Logf("system sample: %+v, workers=%d", s, n)
}
