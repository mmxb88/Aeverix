package core

import (
	"context"
	"fmt"
	"math"
)

const adaptiveGroupThreshold = 8
const adaptiveGroupMinRemaining = 8

// Private adaptive alternative. Start with linear lookup and promote once
// sufficient distinct keys and remaining rows justify a provisional index.
// allowIndex is a caller-owned resource policy, not an automatic RAM sensor.
// Fuel charges every linear comparison, map lookup/insertion, source row,
// output construction and validation. No fuel refund or partial object debit.
// Never iterate the map; first-occurrence order remains deterministic.
func groupNativeObjectListAdaptive(ctx context.Context, l *nativeObjectList, keyPath, sumPath []string, allowIndex bool, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	if l == nil || l.schema == nil || b == nil || charge == nil || len(l.items) > maxObjectListItems {
		return nil, fmt.Errorf("invalid object list grouping")
	}
	keyField, ok := l.schema.resolve(keyPath...)
	if !ok || (keyField.typ != "int" && keyField.typ != "bool" && keyField.typ != "string") {
		return nil, fmt.Errorf("group key requires scalar path")
	}
	withSum := len(sumPath) != 0
	if withSum {
		f, ok := l.schema.resolve(sumPath...)
		if !ok || f.typ != "int" {
			return nil, fmt.Errorf("group sum requires integer path")
		}
	}
	types := []nativeObjectSchemaField{{"key", keyField.typ, nil}, {"count", "int", nil}}
	if withSum {
		types = append(types, nativeObjectSchemaField{"sum", "int", nil})
	}
	s, err := newNativeObjectSchema(types)
	if err != nil {
		return nil, err
	}
	type group struct {
		key        any
		count, sum int64
	}
	var groups [maxObjectListItems]group
	n := 0
	var index map[any]int
	for rowIndex, row := range l.items {
		if err := collectionTick(ctx, charge); err != nil {
			return nil, err
		}
		key, ok := row.lookup(keyPath...)
		if !ok || !nativeReplacementMatches(keyField, key) {
			return nil, fmt.Errorf("group key mismatch")
		}
		var x int64
		if withSum {
			v, ok := row.lookup(sumPath...)
			var valid bool
			x, valid = v.(int64)
			if !ok || !valid {
				return nil, fmt.Errorf("group sum mismatch")
			}
		}
		var i int
		if index == nil {
			for ; i < n; i++ {
				if err := collectionTick(ctx, charge); err != nil {
					return nil, err
				}
				if groups[i].key == key {
					break
				}
			}
		} else {
			if err := collectionTick(ctx, charge); err != nil {
				return nil, err
			}
			var found bool
			i, found = index[key]
			if !found {
				i = n
			}
		}
		if i == n {
			if index != nil {
				if err := collectionTick(ctx, charge); err != nil {
					return nil, err
				}
				index[key] = i
			}
			groups[i].key = key
			n++
			if allowIndex && index == nil && n >= adaptiveGroupThreshold && len(l.items)-rowIndex-1 >= adaptiveGroupMinRemaining {
				// Small initial capacity; growth remains bounded by the 64-row
				// limit. Backfill charges one unit per inserted existing key.
				index = make(map[any]int, n)
				for j := 0; j < n; j++ {
					if err := collectionTick(ctx, charge); err != nil {
						return nil, err
					}
					index[groups[j].key] = j
				}
			}
		}
		g := &groups[i]
		if x > 0 && g.sum > math.MaxInt64-x || x < 0 && g.sum < math.MinInt64-x {
			return nil, fmt.Errorf("integer overflow")
		}
		g.count++
		g.sum += x
	}
	trial := *b
	var rows [maxObjectListItems]*nativeObject
	for i, g := range groups[:n] {
		if err := collectionTick(ctx, charge); err != nil {
			return nil, err
		}
		fields := [3]nativeObjectField{{"key", g.key}, {"count", g.count}, {"sum", g.sum}}
		rows[i], err = trial.build(fields[:len(types)])
		if err != nil {
			return nil, err
		}
	}
	out, err := newNativeObjectList(ctx, s, rows[:n], &trial, charge)
	if err != nil {
		return nil, err
	}
	if err := executionErr(ctx); err != nil {
		return nil, err
	}
	*b = trial
	return out, nil
}
