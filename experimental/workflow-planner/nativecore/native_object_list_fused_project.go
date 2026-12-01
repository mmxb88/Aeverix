package core

import (
	"context"
	"fmt"
)

// Fused filter/project transaction. Keep the same logical intermediate list
// charge and fuel as the two-stage reference but use a private bounded view
// of selected rows instead of allocating a copied intermediate slice.
// The view is never returned. Caller exclusively owns b and charge.
// Any failed stage rolls back the entire object's budget, not consumed fuel.
func filterProjectNativeObjectList(ctx context.Context, l *nativeObjectList, path []string, target any, columns []nativeProjection, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if l == nil || l.schema == nil || b == nil || charge == nil || len(l.items) > maxObjectListItems {
		return nil, fmt.Errorf("invalid object list filter")
	}
	f, ok := l.schema.resolve(path...)
	if !ok || f.typ == "object" || !nativeReplacementMatches(f, target) {
		return nil, fmt.Errorf("object list filter path or type mismatch")
	}
	var selected [maxObjectListItems]*nativeObject
	n := 0
	for _, row := range l.items {
		if err := collectionTick(ctx, charge); err != nil {
			return nil, err
		}
		v, ok := row.lookup(path...)
		if !ok {
			return nil, fmt.Errorf("object list filter path missing")
		}
		if v == target {
			selected[n] = row
			n++
		}
	}
	trial := *b
	nodes, bytes, err := reserveNativeObjectList(ctx, l.schema, selected[:n], &trial, charge)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	view := nativeObjectList{schema: l.schema, items: selected[:n:n], nodes: nodes, bytes: bytes}
	out, err := projectNativeObjectList(ctx, &view, columns, &trial, charge)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	*b = trial
	return out, nil
}
