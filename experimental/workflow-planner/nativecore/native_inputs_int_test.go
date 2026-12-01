package core

import (
	"math/rand"
	"strconv"
	"testing"
)

func baselineBoundInt(s string) (int64, bool) {
	if len(s) == 0 || len(s) > 20 {
		return 0, false
	}
	n, err := strconv.ParseInt(s, 10, 64)
	return n, err == nil && strconv.FormatInt(n, 10) == s
}

func TestBoundIntParity(t *testing.T) {
	check := func(s string) {
		t.Helper()
		a, ok := baselineBoundInt(s)
		b, got := boundInt(s)
		if a != b || ok != got {
			t.Fatalf("%q: (%d,%t) != (%d,%t)", s, a, ok, b, got)
		}
	}
	for _, s := range []string{"", "0", "-0", "+0", "00", "01", "-01", "1", "-1", "9223372036854775807", "9223372036854775808", "-9223372036854775808", "-9223372036854775809", "1_0", " 1", "1\x00", "１２", "123456789012345678901"} {
		check(s)
	}
	r := rand.New(rand.NewSource(42))
	for i := 0; i < 100000; i++ {
		s := strconv.FormatInt(int64(r.Uint64()), 10)
		check(s)
		check("+" + s)
		check("0" + s)
		var raw [24]byte
		n := r.Intn(len(raw) + 1)
		for j := 0; j < n; j++ {
			raw[j] = byte(r.Intn(256))
		}
		check(string(raw[:n]))
	}
}
func BenchmarkBoundInt(b *testing.B) {
	values := []string{"0", "42", "-1", "9007199254740993", "9223372036854775807", "-9223372036854775808", "123456789", "-123456789"}
	for _, tc := range []struct {
		name string
		fn   func(string) (int64, bool)
	}{{"before", baselineBoundInt}, {"after", boundInt}} {
		b.Run(tc.name, func(b *testing.B) {
			b.ReportAllocs()
			for i := 0; i < b.N; i++ {
				if _, ok := tc.fn(values[i%len(values)]); !ok {
					b.Fatal("invalid")
				}
			}
		})
	}
}
