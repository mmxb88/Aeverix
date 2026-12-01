package core

import (
	"context"
	"fmt"
)

// Private stable binary-insertion alternative. Keep the linear reference
// unchanged. Each key read, comparison and result validation consumes fuel.
// The ordered fast path avoids binary search when the last key is <= the
// incoming key (>= descending). Search finds the upper bound, so equal keys
// retain original order. Moves are bounded by 64 rows, not fuel-metered
// individually, as with the reference. Only the result constructor commits
// object charges. No input mutation or new host access.
func sortNativeObjectListBinary(ctx context.Context, l *nativeObjectList, path []string, descending bool, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if l == nil || l.schema == nil || b == nil || charge == nil || len(l.items) > maxObjectListItems {
		return nil, fmt.Errorf("invalid object list sort")
	}
	f, ok := l.schema.resolve(path...)
	if !ok || (f.typ != "int" && f.typ != "string") {
		return nil, fmt.Errorf("sort requires integer or string path")
	}
	var rows [maxObjectListItems]nativeSortRow
	for i, o := range l.items {
		if err := collectionTick(ctx, charge); err != nil {
			return nil, err
		}
		v, ok := o.lookup(path...)
		if !ok || !nativeReplacementMatches(f, v) {
			return nil, fmt.Errorf("sort key mismatch")
		}
		rows[i] = nativeSortRow{o, v}
	}
	before := func(a, z nativeSortRow) (bool, error) {
		if err := collectionTick(ctx, charge); err != nil {
			return false, err
		}
		switch k := a.key.(type) {
		case int64:
			prev := z.key.(int64)
			if descending {
				return k > prev, nil
			}
			return k < prev, nil
		case string:
			prev := z.key.(string)
			if descending {
				return k > prev, nil
			}
			return k < prev, nil
		}
		return false, fmt.Errorf("sort key mismatch")
	}
	for i := 1; i < len(l.items); i++ {
		row := rows[i]
		move, err := before(row, rows[i-1])
		if err != nil {
			return nil, err
		}
		if !move {
			continue
		}
		lo, hi := 0, i-1
		for lo < hi {
			mid := lo + (hi-lo)/2
			move, err := before(row, rows[mid])
			if err != nil {
				return nil, err
			}
			if move {
				hi = mid
			} else {
				lo = mid + 1
			}
		}
		copy(rows[lo+1:i+1], rows[lo:i])
		rows[lo] = row
	}
	var items [maxObjectListItems]*nativeObject
	for i := range l.items {
		items[i] = rows[i].object
	}
	return newNativeObjectList(ctx, l.schema, items[:len(l.items)], b, charge)
}
