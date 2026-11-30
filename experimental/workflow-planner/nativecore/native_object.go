package core

import (
	"fmt"
	"slices"
	"sort"
	"strings"
	"unicode/utf8"
)

// Experimental internal value foundation; not yet accepted by the language or MCP.
const (
	maxObjectFields = 16
	maxObjectDepth  = 8
	maxObjectNodes  = 256
	maxObjectBytes  = 64 << 10
)

type nativeObjectField struct {
	name  string
	value any
}

// nativeObject is immutable after construction. Shared children are charged
// for every occurrence, so aliasing cannot bypass logical tree budgets.
// The zero value is invalid. The counters are not physical heap measurements.
type nativeObject struct {
	fields              []nativeObjectField
	depth, nodes, bytes int
}

func objectFieldName(s string) bool {
	if len(s) == 0 || len(s) > 64 {
		return false
	}
	for i := 0; i < len(s); i++ {
		c := s[i]
		if !(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || i > 0 && (c >= '0' && c <= '9' || c == '_')) {
			return false
		}
	}
	return true
}

// newNativeObject accepts only immutable scalar values or previously built
// objects. Callers must not mutate fields concurrently with construction.
// Construction never publishes a partial object on failure.
func newNativeObject(fields []nativeObjectField) (*nativeObject, error) {
	return buildNativeObject(fields, nil)
}

// Only the internal unmetered constructor may pass a nil budget.
func buildNativeObject(fields []nativeObjectField, budget *nativeObjectBudget) (*nativeObject, error) {
	if len(fields) > maxObjectFields {
		return nil, fmt.Errorf("object field limit")
	}
	var scratch [maxObjectFields]nativeObjectField
	sorted := scratch[:len(fields)]
	copy(sorted, fields)
	slices.SortFunc(sorted, func(a, b nativeObjectField) int { return strings.Compare(a.name, b.name) })
	depth, nodes, bytes := 1, 1, 0
	for i, f := range sorted {
		if !objectFieldName(f.name) || i > 0 && sorted[i-1].name == f.name {
			return nil, fmt.Errorf("invalid or duplicate object field")
		}
		bytes += len(f.name)
		switch v := f.value.(type) {
		case int64:
			nodes++
			bytes += 8
		case bool:
			nodes++
			bytes++
		case string:
			if len(v) > maxObjectBytes || !utf8.ValidString(v) {
				return nil, fmt.Errorf("invalid object string")
			}
			nodes++
			bytes += len(v)
		case *nativeObject:
			if v == nil || v.depth < 1 || v.depth > maxObjectDepth || v.nodes < 1 || v.nodes > maxObjectNodes || v.bytes < 0 || v.bytes > maxObjectBytes {
				return nil, fmt.Errorf("invalid child object")
			}
			depth = max(depth, v.depth+1)
			nodes += v.nodes
			bytes += v.bytes
		default:
			return nil, fmt.Errorf("unsupported object value")
		}
		if depth > maxObjectDepth || nodes > maxObjectNodes || bytes > maxObjectBytes {
			return nil, fmt.Errorf("object budget exceeded")
		}
	}
	if budget != nil {
		if err := budget.charge(nodes, bytes); err != nil {
			return nil, err
		}
	}
	o := &nativeObject{depth: depth, nodes: nodes, bytes: bytes, fields: append([]nativeObjectField(nil), sorted...)}
	// Copy strings only after validation; do not pin caller-owned backing data.
	for i := range o.fields {
		o.fields[i].name = strings.Clone(o.fields[i].name)
		if v, ok := o.fields[i].value.(string); ok {
			o.fields[i].value = strings.Clone(v)
		}
	}
	return o, nil
}

// lookup resolves an exact bounded path without allocating a new object.
// No mutable map or slice is exposed; a returned child remains immutable.
func (o *nativeObject) lookup(path ...string) (any, bool) {
	if len(path) == 0 || len(path) > maxObjectDepth {
		return nil, false
	}
	for i, name := range path {
		if o == nil || !objectFieldName(name) {
			return nil, false
		}
		j := sort.Search(len(o.fields), func(j int) bool { return o.fields[j].name >= name })
		if j == len(o.fields) || o.fields[j].name != name {
			return nil, false
		}
		v := o.fields[j].value
		if i == len(path)-1 {
			return v, true
		}
		o, _ = v.(*nativeObject)
	}
	return nil, false
}
