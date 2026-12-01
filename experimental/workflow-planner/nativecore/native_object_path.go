package core

import "sort"

// resolve finds the exact type and optional child schema at a static path.
// Paths are literal field names, not source code or wildcard expressions.
// This is a checker helper, not yet connected to the language parser.
func (s *nativeObjectSchema) resolve(path ...string) (nativeObjectSchemaField, bool) {
	if len(path) == 0 || len(path) > maxObjectDepth {
		return nativeObjectSchemaField{}, false
	}
	for i, name := range path {
		if s == nil || s.canonical == "" || !objectFieldName(name) {
			return nativeObjectSchemaField{}, false
		}
		j := sort.Search(len(s.fields), func(j int) bool { return s.fields[j].name >= name })
		if j == len(s.fields) || s.fields[j].name != name {
			return nativeObjectSchemaField{}, false
		}
		f := s.fields[j]
		if i == len(path)-1 {
			return f, true
		}
		if f.typ != "object" {
			return nativeObjectSchemaField{}, false
		}
		s = f.child
	}
	return nativeObjectSchemaField{}, false
}
