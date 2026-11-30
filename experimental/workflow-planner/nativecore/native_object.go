package core

import (
	"fmt"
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
	if len(fields) > maxObjectFields {
		return nil, fmt.Errorf("object field limit")
	}
	o := &nativeObject{depth: 1, nodes: 1, fields: append([]nativeObjectField(nil), fields...)}
	sort.Slice(o.fields, func(i, j int) bool { return o.fields[i].name < o.fields[j].name })
	for i, f := range o.fields {
		if !objectFieldName(f.name) || i > 0 && o.fields[i-1].name == f.name {
			return nil, fmt.Errorf("invalid or duplicate object field")
		}
		o.bytes += len(f.name)
		switch v := f.value.(type) {
		case int64:
			o.nodes++
			o.bytes += 8
		case bool:
			o.nodes++
			o.bytes++
		case string:
			if len(v) > maxObjectBytes || !utf8.ValidString(v) {
				return nil, fmt.Errorf("invalid object string")
			}
			o.nodes++
			o.bytes += len(v)
		case *nativeObject:
			if v == nil || v.depth < 1 || v.depth > maxObjectDepth || v.nodes < 1 || v.nodes > maxObjectNodes || v.bytes < 0 || v.bytes > maxObjectBytes {
				return nil, fmt.Errorf("invalid child object")
			}
			o.depth = max(o.depth, v.depth+1)
			o.nodes += v.nodes
			o.bytes += v.bytes
		default:
			return nil, fmt.Errorf("unsupported object value")
		}
		if o.depth > maxObjectDepth || o.nodes > maxObjectNodes || o.bytes > maxObjectBytes {
			return nil, fmt.Errorf("object budget exceeded")
		}
	}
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
