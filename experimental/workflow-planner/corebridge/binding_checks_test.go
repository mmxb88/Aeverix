package corebridge

import (
	"fmt"
	"math/rand"
	"testing"
)

func oldTypedBindings(t DataProgram, programs map[string]DataProgram) bool {
	deps, names := map[string]bool{}, map[string]bool{}
	for _, d := range t.DependsOn {
		deps[d] = true
	}
	for _, b := range t.Bindings {
		if !bindingName(b.Name) || names[b.Name] || !deps[b.From] {
			return false
		}
		if _, ok := programs[b.From]; !ok {
			return false
		}
		names[b.Name] = true
	}
	return true
}

func oldRecordBindings(t RecordProgram, programs map[string]RecordProgram) bool {
	deps, names := map[string]bool{}, map[string]bool{}
	for _, d := range t.DependsOn {
		deps[d] = true
	}
	for _, b := range t.Bindings {
		if !bindingName(b.Name) || names[b.Name] || !deps[b.From] || recordFieldType(programs[b.From].Fields, b.Field) == "" {
			return false
		}
		names[b.Name] = true
	}
	return true
}

func bindingCheckFixture(n int) (DataProgram, RecordProgram, map[string]DataProgram, map[string]RecordProgram) {
	t, r := DataProgram{}, RecordProgram{}
	tp, rp := map[string]DataProgram{}, map[string]RecordProgram{}
	for i := 0; i < n; i++ {
		id, name := fmt.Sprintf("task%d", i), fmt.Sprintf("input_%d", i)
		tp[id] = DataProgram{OutputType: "int"}
		rp[id] = RecordProgram{Fields: []Field{{"value", "int"}}}
		t.DependsOn = append(t.DependsOn, id)
		r.DependsOn = append(r.DependsOn, id)
		t.Bindings = append(t.Bindings, Binding{name, id})
		r.Bindings = append(r.Bindings, FieldBinding{name, id, "value"})
	}
	return t, r, tp, rp
}

func TestBindingChecksParity(t *testing.T) {
	check := func(a DataProgram, b RecordProgram, tp map[string]DataProgram, rp map[string]RecordProgram) {
		t.Helper()
		if validTypedBindings(a, tp) != oldTypedBindings(a, tp) || validRecordBindings(b, rp) != oldRecordBindings(b, rp) {
			t.Fatal(a, b)
		}
	}
	for n := 0; n <= 16; n++ {
		a, b, tp, rp := bindingCheckFixture(n)
		check(a, b, tp, rp)
		if n > 0 {
			b.Bindings[n-1].Field = "missing"
			check(a, b, tp, rp)
			a.Bindings[n-1].From = "missing"
			check(a, b, tp, rp)
		}
	}
	rng := rand.New(rand.NewSource(42))
	for i := 0; i < 10000; i++ {
		n := rng.Intn(17)
		a, b, tp, rp := bindingCheckFixture(n)
		if n > 0 {
			for j := 0; j < rng.Intn(n+1); j++ {
				k := rng.Intn(n)
				switch rng.Intn(5) {
				case 0:
					a.Bindings[k].Name = "bad"
					b.Bindings[k].Name = "bad"
				case 1:
					a.Bindings[k].Name = a.Bindings[0].Name
					b.Bindings[k].Name = b.Bindings[0].Name
				case 2:
					a.DependsOn[k] = "other"
					b.DependsOn[k] = "other"
				case 3:
					delete(tp, a.Bindings[k].From)
					delete(rp, b.Bindings[k].From)
				case 4:
					b.Bindings[k].Field = "missing"
				}
			}
		}
		check(a, b, tp, rp)
	}
}

func BenchmarkBindingChecks(b *testing.B) {
	for _, n := range []int{0, 1, 4, 16} {
		a, r, tp, rp := bindingCheckFixture(n)
		for _, tc := range []struct {
			name string
			fn   func() bool
		}{
			{"typed/before", func() bool { return oldTypedBindings(a, tp) }},
			{"typed/after", func() bool { return validTypedBindings(a, tp) }},
			{"record/before", func() bool { return oldRecordBindings(r, rp) }},
			{"record/after", func() bool { return validRecordBindings(r, rp) }},
		} {
			b.Run(fmt.Sprintf("n%d/%s", n, tc.name), func(b *testing.B) {
				b.ReportAllocs()
				for i := 0; i < b.N; i++ {
					if !tc.fn() {
						b.Fatal("invalid fixture")
					}
				}
			})
		}
	}
}
