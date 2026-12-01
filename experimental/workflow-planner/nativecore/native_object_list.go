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
	if b == nil {
		if err := executionErr(ctx); err != nil { return nil, err }
		return nil, fmt.Errorf("invalid object list input")
	}
	trial := *b
	nodes, bytes, err := reserveNativeObjectList(ctx, s, items, &trial, charge)
	if err != nil { return nil, err }
	out := &nativeObjectList{schema:s, items:append([]*nativeObject(nil), items...), nodes:nodes, bytes:bytes}
	if err := executionErr(ctx); err != nil { return nil, err }
	*b = trial
	return out, nil
}

// Reserve a list's full logical cost without materializing it. The budget
// must be a private transaction copy; the caller commits only on success.
func reserveNativeObjectList(ctx context.Context, s *nativeObjectSchema, items []*nativeObject, trial *nativeObjectBudget, charge func() error) (int, int, error) {
	if err := executionErr(ctx); err != nil { return 0, 0, err }
	if s == nil || s.canonical == "" || trial == nil || charge == nil || len(items) > maxObjectListItems {
		return 0, 0, fmt.Errorf("invalid object list input")
	}
	if err := trial.charge(1, 0); err != nil { return 0, 0, err }
	nodes, bytes := 1, 0
	for _, o := range items {
		if err := executionErr(ctx); err != nil { return 0, 0, err }
		if err := charge(); err != nil { return 0, 0, err }
		if !s.matches(o) { return 0, 0, fmt.Errorf("object list schema mismatch") }
		nodes += o.nodes
		bytes += o.bytes
		if nodes > maxObjectListNodes || bytes > maxObjectListBytes { return 0, 0, fmt.Errorf("object list limit") }
		if err := trial.importObject(o); err != nil { return 0, 0, err }
	}
	return nodes, bytes, nil
}

func (l *nativeObjectList) at(i int) (*nativeObject, bool) {
	if l == nil || i < 0 || i >= len(l.items) { return nil, false }
	return l.items[i], true
}

// Exact scalar equality at a schema-checked path, preserving source order.
// No user callback or coercion. One fuel unit per inspected source row and
// per selected row validated by the result constructor. Output collection
// charges the same full logical costs as any new collection, including aliases.
func filterNativeObjectList(ctx context.Context, l *nativeObjectList, path []string, target any, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil { return nil, err }
	if l == nil || l.schema == nil || b == nil || charge == nil {
		return nil, fmt.Errorf("invalid object list filter")
	}
	f, ok := l.schema.resolve(path...)
	if !ok || f.typ == "object" || !nativeReplacementMatches(f, target) {
		return nil, fmt.Errorf("object list filter path or type mismatch")
	}
	var selected [maxObjectListItems]*nativeObject
	n := 0
	for _, o := range l.items {
		if err := executionErr(ctx); err != nil { return nil, err }
		if err := charge(); err != nil { return nil, err }
		v, ok := o.lookup(path...)
		if !ok { return nil, fmt.Errorf("object list filter path missing") }
		if v == target {
			selected[n] = o
			n++
		}
	}
	return newNativeObjectList(ctx, l.schema, selected[:n], b, charge)
}
