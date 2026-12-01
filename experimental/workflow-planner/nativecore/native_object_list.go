package core

import (
	"context"
	"fmt"
)

const (
	maxObjectListItems = 64
	maxObjectListNodes = 2048
	maxObjectListBytes = 256 << 10
)

// Private homogeneous collection. The schema and items are immutable and
// constructor-created; the caller must not mutate the input slice during use.
// A list charges one container node plus the complete cost of each occurrence.
type nativeObjectList struct {
	schema *nativeObjectSchema
	items []*nativeObject
	nodes, bytes int
}

// Each inspected row consumes one logical instruction through charge. Fuel is
// never refunded; object budget commits only on success. No host access.
func newNativeObjectList(ctx context.Context, s *nativeObjectSchema, items []*nativeObject, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil { return nil, err }
	if s == nil || s.canonical == "" || b == nil || charge == nil || len(items) > maxObjectListItems {
		return nil, fmt.Errorf("invalid object list input")
	}
	trial := *b
	if err := trial.charge(1, 0); err != nil { return nil, err }
	nodes, bytes := 1, 0
	for _, o := range items {
		if err := executionErr(ctx); err != nil { return nil, err }
		if err := charge(); err != nil { return nil, err }
		if !s.matches(o) { return nil, fmt.Errorf("object list schema mismatch") }
		nodes += o.nodes
		bytes += o.bytes
		if nodes > maxObjectListNodes || bytes > maxObjectListBytes { return nil, fmt.Errorf("object list limit") }
		if err := trial.importObject(o); err != nil { return nil, err }
	}
	out := &nativeObjectList{schema:s, items:append([]*nativeObject(nil), items...), nodes:nodes, bytes:bytes}
	if err := executionErr(ctx); err != nil { return nil, err }
	*b = trial
	return out, nil
}

func (l *nativeObjectList) at(i int) (*nativeObject, bool) {
	if l == nil || i < 0 || i >= len(l.items) { return nil, false }
	return l.items[i], true
}

