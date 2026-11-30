package core

import (
	"fmt"
	"sort"
	"strings"
)

// Internal schema only; the parser, VM and wire formats do not consume it yet.
type nativeObjectSchemaField struct {
	name, typ string
	child     *nativeObjectSchema
}

type nativeObjectSchema struct {
	fields       []nativeObjectSchemaField
	depth, nodes int
	canonical    string
}

// The grammar is {name:type;...}, with sorted names and recursive object types.
// Delimiters cannot occur in validated names or primitive type names.
func newNativeObjectSchema(fields []nativeObjectSchemaField) (*nativeObjectSchema, error) {
	if len(fields) > maxObjectFields {
		return nil, fmt.Errorf("schema field limit")
	}
	s := &nativeObjectSchema{depth: 1, nodes: 1, fields: append([]nativeObjectSchemaField(nil), fields...)}
	sort.Slice(s.fields, func(i, j int) bool { return s.fields[i].name < s.fields[j].name })
	size := 2
	for i, f := range s.fields {
		if !objectFieldName(f.name) || i > 0 && s.fields[i-1].name == f.name {
			return nil, fmt.Errorf("invalid or duplicate schema field")
		}
		size += len(f.name) + 2
		switch f.typ {
		case "int", "bool", "string":
			if f.child != nil {
				return nil, fmt.Errorf("unexpected child schema")
			}
			s.nodes++
			size += len(f.typ)
		case "object":
			c := f.child
			if c == nil || c.depth < 1 || c.depth > maxObjectDepth || c.nodes < 1 || c.nodes > maxObjectNodes || c.canonical == "" {
				return nil, fmt.Errorf("invalid child schema")
			}
			s.depth = max(s.depth, c.depth+1)
			s.nodes += c.nodes
			size += len(c.canonical)
		default:
			return nil, fmt.Errorf("unsupported schema type")
		}
		if s.depth > maxObjectDepth || s.nodes > maxObjectNodes {
			return nil, fmt.Errorf("schema budget exceeded")
		}
	}
	var key strings.Builder
	key.Grow(size)
	key.WriteByte('{')
	for i, f := range s.fields {
		s.fields[i].name = strings.Clone(f.name)
		// Store only the fixed vocabulary, never a caller's type substring.
		key.WriteString(f.name)
		key.WriteByte(':')
		switch f.typ {
		case "int":
			s.fields[i].typ = "int"
		case "bool":
			s.fields[i].typ = "bool"
		case "string":
			s.fields[i].typ = "string"
		case "object":
			s.fields[i].typ = "object"
		}
		if f.child != nil {
			key.WriteString(f.child.canonical)
		} else {
			key.WriteString(s.fields[i].typ)
		}
		key.WriteByte(';')
	}
	key.WriteByte('}')
	s.canonical = key.String()
	return s, nil
}

// matches checks exact names and types at every level; values are never coerced.
// Both arguments must originate from the private validated constructors.
func (s *nativeObjectSchema) matches(o *nativeObject) bool {
	if s == nil || o == nil || s.canonical == "" || s.nodes != o.nodes || s.depth != o.depth || len(s.fields) != len(o.fields) {
		return false
	}
	for i, f := range s.fields {
		v := o.fields[i]
		if f.name != v.name {
			return false
		}
		switch f.typ {
		case "int":
			if _, ok := v.value.(int64); !ok {
				return false
			}
		case "bool":
			if _, ok := v.value.(bool); !ok {
				return false
			}
		case "string":
			if _, ok := v.value.(string); !ok {
				return false
			}
		case "object":
			child, ok := v.value.(*nativeObject)
			if !ok || !f.child.matches(child) {
				return false
			}
		default:
			return false
		}
	}
	return true
}
