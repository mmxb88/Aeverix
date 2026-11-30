package corebridge

import (
	"fmt"
	"math/rand"
	"strings"
	"testing"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func recordTextBaseline(values []core.Value, fields []Field, limit int) (string, bool) {
	if len(values) != len(fields) || limit < 0 {
		return "", false
	}
	var text strings.Builder
	for k, f := range fields {
		v := values[k]
		s, ok := typedText(v)
		if !ok || v.Type != f.Type || len(s) > limit-text.Len() {
			return "", false
		}
		text.WriteString(s)
	}
	return text.String(), true
}

func recordTextPtr[T any](v T) *T { return &v }

func recordTextFixture(n int) ([]core.Value, []Field) {
	pool := []core.Value{
		{Type: "int", Int: recordTextPtr("-9223372036854775808")},
		{Type: "string", String: recordTextPtr("é; emit 999;\x00")},
		{Type: "ints", Ints: recordTextPtr([]string{"9007199254740993", "-1", "0"})},
		{Type: "bool", Bool: recordTextPtr(false)},
	}
	values, fields := make([]core.Value, n), make([]Field, n)
	for i := range values {
		values[i] = pool[i%len(pool)]
		fields[i] = Field{Name: fmt.Sprintf("f%d", i), Type: values[i].Type}
	}
	return values, fields
}

func TestRecordTextParity(t *testing.T) {
	check := func(values []core.Value, fields []Field, limit int) {
		t.Helper()
		a, ok := recordTextBaseline(values, fields, limit)
		b, got := recordText(values, fields, limit)
		if a != b || ok != got {
			t.Fatalf("limit %d: (%q,%t) != (%q,%t)", limit, a, ok, b, got)
		}
	}
	for n := 0; n <= 16; n++ {
		values, fields := recordTextFixture(n)
		s, _ := recordTextBaseline(values, fields, 65536)
		for _, limit := range []int{-1, 0, len(s) - 1, len(s), len(s) + 1, 65536} {
			check(values, fields, limit)
		}
	}
	pool := []core.Value{
		{Type: "int"}, {Type: "bool"}, {Type: "string"}, {Type: "ints"}, {Type: "unknown"},
		{Type: "string", String: recordTextPtr("\xff")},
		{Type: "string", String: recordTextPtr("")},
		{Type: "string", String: recordTextPtr("a\nb\x00é")},
		{Type: "bool", Bool: recordTextPtr(true)}, {Type: "bool", Bool: recordTextPtr(false)},
		{Type: "ints", Ints: recordTextPtr([]string{})},
		{Type: "ints", Ints: recordTextPtr([]string{"1", "-2"})},
		{Type: "int", Int: recordTextPtr("9223372036854775807")},
	}
	r := rand.New(rand.NewSource(42))
	for i := 0; i < 10000; i++ {
		n := r.Intn(17)
		values, fields := make([]core.Value, n), make([]Field, n)
		for j := range values {
			values[j] = pool[r.Intn(len(pool))]
			fields[j].Type = values[j].Type
			if r.Intn(8) == 0 {
				fields[j].Type = "wrong"
			}
		}
		check(values, fields, r.Intn(256))
	}
	check(nil, []Field{{Name: "x", Type: "int"}}, 64)
}

func BenchmarkRecordText(b *testing.B) {
	for _, n := range []int{1, 4, 16} {
		values, fields := recordTextFixture(n)
		for _, tc := range []struct {
			name string
			fn   func([]core.Value, []Field, int) (string, bool)
		}{{"before", recordTextBaseline}, {"after", recordText}} {
			b.Run(fmt.Sprintf("%d/%s", n, tc.name), func(b *testing.B) {
				b.ReportAllocs()
				for i := 0; i < b.N; i++ {
					if s, ok := tc.fn(values, fields, 65536); !ok || len(s) == 0 {
						b.Fatal("invalid output")
					}
				}
			})
		}
	}
}
