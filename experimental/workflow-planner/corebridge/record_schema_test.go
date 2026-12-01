package corebridge

import (
	"fmt"
	"math/rand"
	"testing"
)

func baselineRecordSchema(fields []Field) (map[string]string, bool) {
	if len(fields) == 0 || len(fields) > MaxRecordFields {
		return nil, false
	}
	schema := make(map[string]string, len(fields))
	for _, f := range fields {
		if !fieldName(f.Name) || !typedType(f.Type) || schema[f.Name] != "" {
			return nil, false
		}
		schema[f.Name] = f.Type
	}
	return schema, true
}

func TestRecordSchemaParity(t *testing.T) {
	r := rand.New(rand.NewSource(42))
	names := []string{"a", "b", "c", "d", "A", "x_1", "", "1x", "x.y", "é"}
	types := []string{"int", "bool", "string", "ints", "", "object"}
	check := func(fields []Field) {
		t.Helper()
		old, ok := baselineRecordSchema(fields)
		if validRecordFields(fields) != ok {
			t.Fatal(fields, ok)
		}
		if ok {
			for _, name := range append(names, "missing") {
				if recordFieldType(fields, name) != old[name] {
					t.Fatal(fields, name)
				}
			}
			for _, f := range fields {
				if recordFieldType(fields, f.Name) != old[f.Name] {
					t.Fatal(f)
				}
			}
		}
	}
	for n := 0; n <= 17; n++ {
		fs := make([]Field, n)
		for i := range fs {
			fs[i] = Field{fmt.Sprintf("field%d", i), types[i%4]}
		}
		check(fs)
		if n > 1 {
			fs[n-1] = fs[0]
			check(fs)
		}
	}
	for i := 0; i < 10000; i++ {
		fs := make([]Field, r.Intn(18))
		for j := range fs {
			fs[j] = Field{names[r.Intn(len(names))], types[r.Intn(len(types))]}
		}
		check(fs)
	}
}

// Keep the baseline schema alive like the original backend does.
var recordSchemaSink map[string]string
var recordTypeSink string

func BenchmarkRecordSchema(b *testing.B) {
	for _, n := range []int{1, 4, 16} {
		fields := make([]Field, n)
		for i := range fields {
			fields[i] = Field{fmt.Sprintf("field%d", i), "int"}
		}
		for _, queries := range []int{1, 16} {
			for _, scan := range []bool{false, true} {
				name := "map"
				if scan {
					name = "scan"
				}
				b.Run(fmt.Sprintf("n%d/q%d/%s", n, queries, name), func(b *testing.B) {
					b.ReportAllocs()
					for i := 0; i < b.N; i++ {
						if scan {
							if !validRecordFields(fields) {
								b.Fatal("invalid schema")
							}
							for j := 0; j < queries; j++ {
								recordTypeSink = recordFieldType(fields, fields[j%n].Name)
							}
						} else {
							schema, ok := baselineRecordSchema(fields)
							if !ok {
								b.Fatal("invalid schema")
							}
							recordSchemaSink = schema
							for j := 0; j < queries; j++ {
								recordTypeSink = schema[fields[j%n].Name]
							}
						}
						if recordTypeSink != "int" {
							b.Fatal("invalid lookup")
						}
					}
				})
			}
		}
	}
}
