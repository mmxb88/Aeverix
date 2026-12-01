package core

import (
	"fmt"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func TestCacheHitDuringMiss(t *testing.T) {
	var c Cache
	warm, err := c.Get("emit 42;")
	if err != nil {
		t.Fatal(err)
	}
	started, release, finished := make(chan struct{}), make(chan struct{}), make(chan struct{})

	go func() {
		defer close(finished)
		_, err := c.get("emit 7;", func(src string) (*Program, error) { close(started); <-release; return Compile(src) })
		if err != nil {
			t.Error(err)
		}
	}()
	<-started
	done := make(chan struct{})
	defer func() { close(release); <-finished; <-done }()
	go func() {
		defer close(done)
		got, e := c.Get("emit 42;")
		if e != nil || got != warm || c.Stats().Entries != 1 {
			t.Error("warm hit or stats changed", e)
		}
	}()
	select {
	case <-done:
	case <-time.After(2 * time.Second):
		t.Error("hit blocked by compilation")
	}
	// Release the miss before returning, including on failure.
	select {
	case <-finished:
		t.Error("miss completed before release")
	default:
	}
}

func TestCacheConcurrentMissCoalesced(t *testing.T) {
	var c Cache
	var calls atomic.Int32
	var wg sync.WaitGroup
	results := make([]*Program, 64)
	for i := range results {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			p, e := c.get("emit 42;", func(s string) (*Program, error) { calls.Add(1); return Compile(s) })
			if e != nil {
				t.Error(e)
			}
			results[i] = p
		}(i)
	}
	wg.Wait()
	if calls.Load() != 1 || results[0] == nil || c.Stats().Entries != 1 {
		t.Fatal(calls.Load(), c.Stats())
	}
	for _, p := range results {
		if p != results[0] {
			t.Fatal("different program")
		}
	}
}

func TestCacheFailedMissKeepsWarm(t *testing.T) {
	var c Cache
	p, e := c.Get("emit 42;")
	if e != nil {
		t.Fatal(e)
	}
	before := c.Stats()
	for i := 0; i < 3; i++ {
		if _, e := c.Get("emit +;"); e == nil {
			t.Fatal("accepted invalid program")
		}
	}
	got, e := c.Get("emit 42;")
	if e != nil || got != p || c.Stats() != before {
		t.Fatal(e, c.Stats())
	}
}

// Each iteration performs exactly 64 warm lookups and one concurrent unique
// compilation. Report elapsed lookup-batch time separately from total time.
func BenchmarkCacheWarmConcurrentMiss(b *testing.B) {
	var c Cache
	const warm = "emit 42;"
	if _, e := c.Get(warm); e != nil {
		b.Fatal(e)
	}
	base := strings.Repeat("emit 1;\n", 200)
	var elapsed time.Duration
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		done := make(chan error, 1)
		started := make(chan struct{})
		source := fmt.Sprintf("%semit %d;", base, i)
		go func() { close(started); _, e := c.Get(source); done <- e }()
		<-started
		start := time.Now()
		for j := 0; j < 64; j++ {
			if _, e := c.Get(warm); e != nil {
				b.Fatal(e)
			}
		}
		elapsed += time.Since(start)
		if e := <-done; e != nil {
			b.Fatal(e)
		}
	}
	b.ReportMetric(float64(elapsed.Nanoseconds())/float64(b.N*64), "warm-ns/lookup")
}
