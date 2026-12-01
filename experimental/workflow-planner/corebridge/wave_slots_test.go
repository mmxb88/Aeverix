package corebridge

import (
	"fmt"
	"reflect"
	"testing"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func TestWaveSlotsIsolation(t *testing.T) {
	if waveInputs(0) != nil {
		t.Fatal("empty input should not allocate a map")
	}
	const width = 4
	slots := make([]waveSlot[core.Value], width)
	records := make([]waveSlot[map[string]core.Value], width)
	for i := range slots {
		slots[i].inputs = waveInputs(1)
		records[i].inputs = waveInputs(1)
		v := fmt.Sprint(i)
		slots[i].inputs["input_x"] = core.Value{Type: "int", Int: &v}
		records[i].inputs["input_x"] = slots[i].inputs["input_x"]
	}
	runWaveTasks(width, func(i int) {
		slots[i].result = slots[i].inputs["input_x"]
		records[i].result = map[string]core.Value{"x": records[i].inputs["input_x"]}
	})
	for i, slot := range slots {
		if slot.result.Int == nil || *slot.result.Int != fmt.Sprint(i) || !reflect.DeepEqual(slot.result, records[i].result["x"]) {
			t.Fatal(i, slot, records[i])
		}
		delete(slot.inputs, "input_x")
		if len(records[i].inputs) != 1 {
			t.Fatal("aliased input map")
		}
	}
}

// Isolated staging benchmark: no native execution, workflow validation or MCP.
// Inputs are resolved before dispatch and worker results are collected after it.
func BenchmarkWaveSlots(b *testing.B) {
	v := "42"
	value := core.Value{Type: "int", Int: &v}
	for _, width := range []int{1, 4} {
		for _, count := range []int{0, 1, 16} {
			names := make([]string, count)
			for j := range names {
				names[j] = fmt.Sprintf("input_%d", j)
			}
			for _, record := range []bool{false, true} {
				name := "typed"
				if record {
					name = "record"
				}
				b.Run(fmt.Sprintf("%s/w%d/n%d", name, width, count), func(b *testing.B) {
					if record {
						benchWaveSlots(b, width, names, value, func(v core.Value) map[string]core.Value { return map[string]core.Value{"x": v} })
					} else {
						benchWaveSlots(b, width, names, value, func(v core.Value) core.Value { return v })
					}
				})
			}
		}
	}
}

func benchWaveSlots[T any](b *testing.B, width int, names []string, v core.Value, convert func(core.Value) T) {
	for _, combined := range []bool{false, true} {
		name := "before"
		if combined {
			name = "after"
		}
		b.Run(name, func(b *testing.B) {
			b.ReportAllocs()
			for k := 0; k < b.N; k++ {
				if combined {
					slots := make([]waveSlot[T], width)
					for i := range slots {
						slots[i].inputs = waveInputs(len(names))
						for _, n := range names {
							slots[i].inputs[n] = v
						}
					}
					runWaveTasks(width, func(i int) {
						if len(slots[i].inputs) != len(names) {
							b.Error("invalid input count")
						}
						slots[i].result = convert(v)
					})
					for _, slot := range slots {
						if !reflect.DeepEqual(slot.result, convert(v)) {
							b.Fatal("invalid result")
						}
					}
				} else {
					inputs := make([]map[string]core.Value, width)
					for i := range inputs {
						inputs[i] = map[string]core.Value{}
						for _, n := range names {
							inputs[i][n] = v
						}
					}
					results := make([]T, width)
					runWaveTasks(width, func(i int) {
						if len(inputs[i]) != len(names) {
							b.Error("invalid input count")
						}
						results[i] = convert(v)
					})
					for _, result := range results {
						if !reflect.DeepEqual(result, convert(v)) {
							b.Fatal("invalid result")
						}
					}
				}
			}
		})
	}
}
