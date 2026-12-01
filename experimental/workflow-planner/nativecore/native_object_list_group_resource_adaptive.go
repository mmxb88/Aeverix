package core

import (
	"context"
	"fmt"
	"math"
)

// Private adaptive kernel. Index lookup computes the exact ordinal cost of
// the reference scan; no change to deterministic successful fuel or budget.
// Physical scratch admission is advisory and explicit, not a RAM guarantee.
func groupNativeObjectListResourceAdaptive(ctx context.Context, l *nativeObjectList, keyPath, sumPath []string, b *nativeObjectBudget, charge func() error, bulk func(int) error, indexed bool) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil { return nil, err }
	if l == nil || l.schema == nil || b == nil || charge == nil || bulk == nil || len(l.items)>maxObjectListItems { return nil, fmt.Errorf("invalid object list grouping") }
	keyField, ok := l.schema.resolve(keyPath...)
	if !ok || (keyField.typ != "int" && keyField.typ != "bool" && keyField.typ != "string") { return nil, fmt.Errorf("group key requires scalar path") }
	withSum := len(sumPath) != 0
	if withSum {
		f, ok := l.schema.resolve(sumPath...)
		if !ok || f.typ != "int" { return nil, fmt.Errorf("group sum requires integer path") }
	}
	types := []nativeObjectSchemaField{{"key", keyField.typ, nil}, {"count", "int", nil}}
	if withSum { types = append(types, nativeObjectSchemaField{"sum", "int", nil}) }
	s, err := newNativeObjectSchema(types)
	if err != nil { return nil, err }
	type group struct { key any; count, sum int64 }
	var groups [maxObjectListItems]group
	n := 0
	var index map[any]int
	if indexed {index=make(map[any]int,len(l.items))}
	for _, row := range l.items {
		if err := collectionTick(ctx, charge); err != nil { return nil, err }
		key, ok := row.lookup(keyPath...)
		if !ok || !nativeReplacementMatches(keyField, key) { return nil, fmt.Errorf("group key mismatch") }
		var x int64
		if withSum {
			v, ok := row.lookup(sumPath...)
			var valid bool
			x, valid = v.(int64)
			if !ok || !valid { return nil, fmt.Errorf("group sum mismatch") }
		}
		i := 0
		if indexed {
			pos,found:=index[key]
			cost:=n
			if found {i=pos;cost=pos+1} else {i=n}
			if err:=executionErr(ctx);err!=nil{return nil,err}
			if err:=bulk(cost);err!=nil{return nil,err}
		} else {
			for ; i < n; i++ {
				if err := collectionTick(ctx, charge); err != nil { return nil, err }
				if groups[i].key == key { break }
			}
		}
		if i == n {
			if indexed {index[key]=i}
			groups[i].key = key; n++
		}
		g := &groups[i]
		if x > 0 && g.sum > math.MaxInt64-x || x < 0 && g.sum < math.MinInt64-x { return nil, fmt.Errorf("integer overflow") }
		g.count++
		g.sum += x
	}
	trial := *b
	var rows [maxObjectListItems]*nativeObject
	for i, g := range groups[:n] {
		if err := collectionTick(ctx, charge); err != nil { return nil, err }
		fields := [3]nativeObjectField{{"key", g.key}, {"count", g.count}, {"sum", g.sum}}
		rows[i], err = trial.build(fields[:len(types)])
		if err != nil { return nil, err }
	}
	out, err := newNativeObjectList(ctx, s, rows[:n], &trial, charge)
	if err != nil { return nil, err }
	if err := executionErr(ctx); err != nil { return nil, err }
	*b = trial
	return out, nil
}
