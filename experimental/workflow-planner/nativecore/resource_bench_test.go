package core

import "testing"

var benchmarkResourceSink ResourceSample

func BenchmarkSystemResources(b *testing.B) {
	b.ReportAllocs()
	for i := 0; i < b.N; i++ {
		benchmarkResourceSink = SystemResources()
	}
}
