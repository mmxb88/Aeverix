package corebridge

import (
	"context"
	"fmt"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func BenchmarkInlineWave(b *testing.B) {
	for _, width := range []int{1, 4} {
		for _, record := range []bool{false, true} {
			name := fmt.Sprintf("typed%d", width)
			if record {
				name = fmt.Sprintf("record%d", width)
			}
			b.Run(name, func(b *testing.B) {
				var cache core.BoundCache
				ctx := WithBoundWorkflowCache(context.Background(), &cache)
				ts := make([]DataProgram, 8)
				rs := make([]RecordProgram, 8)
				for i := range ts {
					p := workflow.Program{Task: workflow.Task{ID: fmt.Sprintf("t%d", i), Fuel: 100}, Code: "emit 6 * 7;"}
					ts[i] = DataProgram{Program: p, OutputType: "int"}
					rs[i] = RecordProgram{Program: p, Fields: []Field{{"value", "int"}}}
				}
				p := workflow.Policy{Workers: width, Fuel: 800, OutputBytes: 256, AllowEmit: true}
				run := func() {
					if record {
						r, e := ExecuteRecords(ctx, rs, p)
						if e != nil || len(r.Records) != 8 || r.Records["t7"]["value"].Int == nil || *r.Records["t7"]["value"].Int != "42" {
							b.Fatal(r, e)
						}
					} else {
						r, e := ExecuteTyped(ctx, ts, p)
						if e != nil || len(r.Values) != 8 || r.Values["t7"].Int == nil || *r.Values["t7"].Int != "42" {
							b.Fatal(r, e)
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
