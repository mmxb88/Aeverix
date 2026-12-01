package core

import (
	"context"
	"fmt"
)

// A projection selects a scalar path and gives it an explicit output name.
// It never evaluates source code or mutates the original list.
type nativeProjection struct { name string; path []string }

func projectNativeObjectList(ctx context.Context, l *nativeObjectList, columns []nativeProjection, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil { return nil, err }
	if l == nil || l.schema == nil || b == nil || charge == nil || len(columns) == 0 || len(columns) > maxObjectFields { return nil, fmt.Errorf("invalid object list projection") }
	var types [maxObjectFields]nativeObjectSchemaField
	for i, c := range columns {
		f, ok := l.schema.resolve(c.path...)
		if !ok || f.typ == "object" || !objectFieldName(c.name) { return nil, fmt.Errorf("invalid projection column") }
		types[i] = nativeObjectSchemaField{name:c.name, typ:f.typ}
	}
	s, err := newNativeObjectSchema(types[:len(columns)])
	if err != nil { return nil, err }
	trial := *b
	var rows [maxObjectListItems]*nativeObject
	var fields [maxObjectFields]nativeObjectField
	for i, o := range l.items {
		for j, c := range columns {
			if err := collectionTick(ctx, charge); err != nil { return nil, err }
			v, ok := o.lookup(c.path...)
			if !ok { return nil, fmt.Errorf("projection path missing") }
			fields[j] = nativeObjectField{name:c.name, value:v}
		}
		rows[i], err = trial.build(fields[:len(columns)])
		if err != nil { return nil, err }
	}
	out, err := newNativeObjectList(ctx, s, rows[:len(l.items)], &trial, charge)
	if err != nil { return nil, err }
	if err := executionErr(ctx); err != nil { return nil, err }
	*b = trial
	return out, nil
}

func collectionTick(ctx context.Context, charge func() error) error {
	if err := executionErr(ctx); err != nil { return err }
	return charge()
}

type nativeSortRow struct { object *nativeObject; key any }

// Stable insertion sort is deliberately bounded by the 64-row list ceiling.
// Charge once per key extraction and comparison, plus per result row in the
// list constructor. Equal keys never move past one another, even descending.
func sortNativeObjectList(ctx context.Context, l *nativeObjectList, path []string, descending bool, b *nativeObjectBudget, charge func() error) (*nativeObjectList, error) {
	if err := executionErr(ctx); err != nil { return nil, err }
	if l == nil || l.schema == nil || b == nil || charge == nil { return nil, fmt.Errorf("invalid object list sort") }
	f, ok := l.schema.resolve(path...)
	if !ok || (f.typ != "int" && f.typ != "string") { return nil, fmt.Errorf("sort requires integer or string path") }
	var rows [maxObjectListItems]nativeSortRow
	for i, o := range l.items {
		if err := collectionTick(ctx, charge); err != nil { return nil, err }
		v, ok := o.lookup(path...)
		if !ok || !nativeReplacementMatches(f,v) { return nil, fmt.Errorf("sort key mismatch") }
		rows[i] = nativeSortRow{o,v}
	}
	for i:=1; i<len(l.items); i++ {
		row := rows[i]
		j := i
		for j>0 {
			if err := collectionTick(ctx, charge); err != nil { return nil, err }
			var before bool
			switch k := row.key.(type) {
			case int64:
				prev := rows[j-1].key.(int64)
				if descending { before = k > prev } else { before = k < prev }
			case string:
				prev := rows[j-1].key.(string)
				if descending { before = k > prev } else { before = k < prev }
			}
			if !before { break }
			rows[j] = rows[j-1]
			j--
		}
		rows[j] = row
	}
	var items [maxObjectListItems]*nativeObject
	for i := range l.items { items[i] = rows[i].object }
	return newNativeObjectList(ctx, l.schema, items[:len(l.items)], b, charge)
}
