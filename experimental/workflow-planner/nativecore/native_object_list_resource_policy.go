package core

import (
	"context"
	"fmt"
)

// collectionIndexAllowed is a private advisory policy for optional collection
// scratch indexes. Reuse the scheduler's worker allowance and require an
// additional allowance beyond its base reserve and per-worker allowance.
// The observation is not a reservation and does not prove physical memory
// availability. Unknown or malformed samples always disable optional indexes.
// workers is the trusted host's upper bound on simultaneous active workers,
// not a count supplied by a program or MCP request.
func collectionIndexAllowed(s ResourceSample, workers int) bool {
	if workers < 1 || workers > MaxSchedulerWorkers ||
		s.CPUs < 1 || !s.MemoryKnown {
		return false
	}
	if workers > AdaptiveWorkers(s) {
		return false
	}
	return s.Headroom >= uint64(workers+2)*workerAllowance
}

// groupNativeObjectListResourceAware takes one fresh trusted observation at
// the operation boundary. No probing inside collection loops, background work,
// global state or retention of the sample. A nil sampler uses the conservative
// reference metering path. Running operations do not switch policy if pressure
// changes; future calls resample. Resource choice changes the experimental
// fuel contract and must not be exposed as portable execution semantics.
func groupNativeObjectListResourceAware(ctx context.Context, l *nativeObjectList, keyPath, sumPath []string, workers int, sample func() ResourceSample, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if l == nil || l.schema == nil || b == nil || charge == nil || len(l.items) > maxObjectListItems || workers < 1 || workers > MaxSchedulerWorkers {
		return nil, fmt.Errorf("invalid resource-aware grouping input")
	}
	// Validate both paths before consulting any host callback.
	k, ok := l.schema.resolve(keyPath...)
	if !ok || (k.typ != "int" && k.typ != "bool" && k.typ != "string") {
		return nil, fmt.Errorf("group key requires scalar path")
	}
	if len(sumPath) != 0 {
		f, ok := l.schema.resolve(sumPath...)
		if !ok || f.typ != "int" {
			return nil, fmt.Errorf("group sum requires integer path")
		}
	}
	allow := false
	// Small collections cannot promote; boolean keys have at most two
	// distinct values. Do not spend a resource observation on either.
	if sample != nil && k.typ != "bool" && len(l.items) >= adaptiveGroupThreshold+adaptiveGroupMinRemaining {
		allow = collectionIndexAllowed(sample(), workers)
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	return groupNativeObjectListAdaptive(ctx, l, keyPath, sumPath, allow, b, charge)
}
