package core

import (
	"fmt"
	"testing"
)

// This reproduces the simulated sequence with the actual BoundCache, not
// the MCP scheduler. The source corpus is synthetic, intentionally small,
// and all lookups are serial so membership cannot change between observations.
func diagnosticCacheCorpus(tasks int) []string {
	sources := make([]string, 12+tasks-1)
	for i := range sources {
		sources[i] = fmt.Sprintf("emit input_x + %d;", i)
	}
	sequence := make([]string, 0, 96*tasks)
	for i := 0; i < 96; i++ {
		sequence = append(sequence, sources[i%12])
		sequence = append(sequence, sources[12:]...)
	}
	return sequence
}

func TestBoundCacheWorkingSetDiagnostic(t *testing.T) {
	// Independent LRU predictions. The observations below are from the
	// real cache map, not from updating a second simulated LRU.
	cases := []struct {
		tasks, capacity, misses, evictions int
	}{
		{2, 0, 192, 0}, {2, 4, 97, 93}, {2, 8, 97, 89}, {2, 16, 13, 0},
		{8, 0, 768, 0}, {8, 4, 768, 764}, {8, 8, 103, 95}, {8, 16, 103, 87},
		{16, 0, 1536, 0}, {16, 4, 1536, 1532}, {16, 8, 1536, 1528}, {16, 16, 111, 95},
	}
	types := map[string]string{"input_x": "int"}
	policy := Permissions{AllowEmit: true}
	for _, tc := range cases {
		t.Run(fmt.Sprintf("tasks%d/cap%d", tc.tasks, tc.capacity), func(t *testing.T) {
			var c BoundCache
			if err := c.SetMaxEntries(tc.capacity); err != nil {
				t.Fatal(err)
			}
			hits, misses, evictions := 0, 0, 0
			sequence := diagnosticCacheCorpus(tc.tasks)
			for _, src := range sequence {
				key := boundCacheKey{source: src, schema: "input_x:int;", policy: policy}
				// This cache is owned exclusively by this test goroutine.
				old := c.entries[key]
				var previous *BoundProgram
				if old != nil {
					previous = old.program
				}
				before := len(c.entries)
				p, err := c.Get(src, types, policy)
				if err != nil || p == nil {
					t.Fatal(err)
				}
				retained := c.entries[key]
				after := len(c.entries)
				if previous != nil {
					hits++
					if p != previous || retained == nil || retained.program != p || after != before {
						t.Fatal("cache hit changed handle or occupancy")
					}
				} else {
					misses++
					if tc.capacity == 0 {
						if retained != nil || after != 0 {
							t.Fatal("disabled retention stored an entry")
						}
					} else {
						if retained == nil || retained.program != p {
							t.Fatal("small valid program was not retained")
						}
						removed := before + 1 - after
						if removed < 0 || removed > before {
							t.Fatal("invalid eviction count")
						}
						evictions += removed
					}
				}
				if after > tc.capacity {
					t.Fatal("capacity exceeded")
				}
			}
			t.Logf("lookups=%d hits=%d misses=%d evictions=%d retained=%d", len(sequence), hits, misses, evictions, c.Stats().Entries)
			if hits+misses != len(sequence) || misses != tc.misses || evictions != tc.evictions {
				t.Fatal("actual cache events disagree with predicted sequence")
			}
		})
	}
}

// Separate uninstrumented timing: a batch contains 96 synthetic requests.
// No test observer, VM execution, JSON, worker scheduling or process RSS.
func BenchmarkBoundCacheWorkingSetDiagnostic(b *testing.B) {
	types := map[string]string{"input_x": "int"}
	policy := Permissions{AllowEmit: true}
	for _, tasks := range []int{2, 8, 16} {
		sequence := diagnosticCacheCorpus(tasks)
		for _, capacity := range []int{0, 4, 8, 16} {
			b.Run(fmt.Sprintf("tasks%d/cap%d", tasks, capacity), func(b *testing.B) {
				b.ReportAllocs()
				b.ResetTimer()
				for i := 0; i < b.N; i++ {
					var c BoundCache
					if err := c.SetMaxEntries(capacity); err != nil {
						b.Fatal(err)
					}
					for _, src := range sequence {
						if p, err := c.Get(src, types, policy); err != nil || p == nil {
							b.Fatal(err)
						}
					}
				}
				b.ReportMetric(float64(len(sequence)), "lookups/op")
			})
		}
	}
}
