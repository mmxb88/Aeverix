package corebridge

import (
	"context"
	"testing"
)

// End-to-end host calls, including validation, graph construction, execution
// and structured result collection; no LLM, MCP serialization or networking.
func BenchmarkWorkflowRecords(b *testing.B) {
	p := dataPolicy()
	p.OutputBytes = 1024
	tasks := recordExample()
	ctx := context.Background()
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		x, e := ExecuteRecords(ctx, tasks, p)
		if e != nil || !*x.Records["verify"]["approved"].Bool {
			b.Fatal(x, e)
		}
	}
}
func BenchmarkWorkflowTyped(b *testing.B) {
	p := dataPolicy()
	p.OutputBytes = 1024
	tasks := []DataProgram{dp("a", "emit ints(6,7,29);", "ints", nil), dp("b", "emit list_sum(input_x);", "int", []string{"a"}, Binding{"input_x", "a"}), dp("c", "emit list_max(input_x);", "int", []string{"a"}, Binding{"input_x", "a"}), dp("z", "emit input_sum == 42 && input_max == 29;", "bool", []string{"b", "c"}, Binding{"input_sum", "b"}, Binding{"input_max", "c"})}
	ctx := context.Background()
	b.ReportAllocs()
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		x, e := ExecuteTyped(ctx, tasks, p)
		if e != nil || !*x.Values["z"].Bool {
			b.Fatal(x, e)
		}
	}
}
