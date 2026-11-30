package corebridge

import "slices"

// Callers have already enforced the 16-binding and 16-dependency ceilings.
// The declarations are private copies; scan them without building temporary sets.
func validTypedBindings(t DataProgram, programs map[string]DataProgram) bool {
	for i, b := range t.Bindings {
		if !bindingName(b.Name) || !slices.Contains(t.DependsOn, b.From) {
			return false
		}
		if _, ok := programs[b.From]; !ok {
			return false
		}
		for _, prev := range t.Bindings[:i] {
			if prev.Name == b.Name {
				return false
			}
		}
	}
	return true
}

func validRecordBindings(t RecordProgram, programs map[string]RecordProgram) bool {
	for i, b := range t.Bindings {
		if !bindingName(b.Name) || !slices.Contains(t.DependsOn, b.From) || recordFieldType(programs[b.From].Fields, b.Field) == "" {
			return false
		}
		for _, prev := range t.Bindings[:i] {
			if prev.Name == b.Name {
				return false
			}
		}
	}
	return true
}
