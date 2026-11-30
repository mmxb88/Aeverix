package corebridge

import core "github.com/mmxb88/Aeverix/reconstruction/core"

// Each worker writes only its own result slot. Inputs are populated before
// dispatch and results are published only after the entire wave succeeds.
type waveSlot[T any] struct {
	inputs map[string]core.Value
	result T
}

// A nil input map has the same length and iteration semantics as an empty
// map for the native decoder. Do not allocate one for a task without bindings.
func waveInputs(n int) map[string]core.Value {
	if n == 0 {
		return nil
	}
	return make(map[string]core.Value, n)
}
