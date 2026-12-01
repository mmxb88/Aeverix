package core

import (
	"context"
	"fmt"
)

// Indexed implementation of the reference fuel contract. Charge skipped
// comparisons in right-row order, before constructing the corresponding
// match, and charge the trailing unmatched suffix before the next left row.
// No map iteration, no result reordering, no speculative object debit.
// Index preparation is bounded physical work, not extra logical fuel.
func joinNativeObjectListsResourceIndexed(ctx context.Context, left, right *nativeObjectList, leftPath, rightPath []string, b *nativeObjectBudget, charge func() error, bulk func(int)error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if left == nil || right == nil || left.schema == nil || right.schema == nil || b == nil || charge == nil || bulk == nil || len(left.items) > maxObjectListItems || len(right.items) > maxObjectListItems {
		return nil, fmt.Errorf("invalid object list join")
	}
	lf, lok := left.schema.resolve(leftPath...)
	rf, rok := right.schema.resolve(rightPath...)
	if !lok || !rok || lf.typ != rf.typ || (lf.typ != "int" && lf.typ != "bool" && lf.typ != "string") {
		return nil, fmt.Errorf("join requires matching scalar key types")
	}
	schema, err := newNativeObjectSchema([]nativeObjectSchemaField{{"left", "object", left.schema}, {"right", "object", right.schema}})
	if err != nil {
		return nil, err
	}
	var lk, rk [maxObjectListItems]any
	// Validate keys in the same order as the reference before constructing
	// any joined rows. Only comparable scalar values enter the map.
	for i, row := range left.items {
		if err := collectionTick(ctx, charge); err != nil {
			return nil, err
		}
		v, ok := row.lookup(leftPath...)
		if !ok || !nativeReplacementMatches(lf, v) {
			return nil, fmt.Errorf("left join key mismatch")
		}
		lk[i] = v
	}
	for i, row := range right.items {
		if err := collectionTick(ctx, charge); err != nil {
			return nil, err
		}
		v, ok := row.lookup(rightPath...)
		if !ok || !nativeReplacementMatches(rf, v) {
			return nil, fmt.Errorf("right join key mismatch")
		}
		rk[i] = v
	}
	type chain struct{ first, last int }
	index := make(map[any]chain, len(right.items))
	var next [maxObjectListItems]int
	for i, key := range rk[:len(right.items)] {
		if err := executionErr(ctx); err != nil {
			return nil, err
		}
		c := index[key]
		if c.first == 0 {
			c.first = i + 1
		} else {
			next[c.last-1] = i + 1
		}
		c.last = i + 1
		index[key] = c
	}
	trial := *b
	var rows [maxObjectListItems]*nativeObject
	n, nodes, bytes := 0, 1, 0
	for i, a := range left.items {
		if err := executionErr(ctx); err != nil {return nil,err}
		previous:=0
		for j := index[lk[i]].first; j != 0; j = next[j-1] {
			// j is one-based. This includes the matched comparison.
			if err:=bulk(j-previous);err!=nil{return nil,err}
			previous=j
			if n == maxObjectListItems {
				return nil, fmt.Errorf("join result item limit")
			}
			z := right.items[j-1]
			rowNodes, rowBytes := 1+a.nodes+z.nodes, 9+a.bytes+z.bytes
			if rowNodes > maxObjectNodes || rowBytes > maxObjectBytes || nodes+rowNodes > maxObjectListNodes || bytes+rowBytes > maxObjectListBytes {
				return nil, fmt.Errorf("join result logical limit")
			}
			if err := collectionTick(ctx, charge); err != nil {
				return nil, err
			}
			fields := [2]nativeObjectField{{"left", a}, {"right", z}}
			rows[n], err = trial.build(fields[:])
			if err != nil {
				return nil, err
			}
			n++
			nodes += rowNodes
			bytes += rowBytes
		}
		if err:=bulk(len(right.items)-previous);err!=nil{return nil,err}
	}
	out, err := newNativeObjectList(ctx, schema, rows[:n], &trial, charge)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	*b = trial
	return out, nil
}
