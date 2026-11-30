package corebridge

import (
	"fmt"
	"math/rand"
	"strconv"
	"strings"
	"testing"
)

func oldTypedIntsText(xs []string) string {
	return "[" + strings.Join(xs, ", ") + "]\n"
}

func TestTypedIntsTextParity(t *testing.T) {
	check := func(xs []string) {
		t.Helper()
		if got, want := typedIntsText(xs), oldTypedIntsText(xs); got != want {
			t.Fatalf("got %q, want %q", got, want)
		}
	}
	check(nil)
	check([]string{})
	check([]string{"-9223372036854775808", "9223372036854775807", "9007199254740993"})
	r := rand.New(rand.NewSource(42))
	for n := 0; n <= 256; n++ {
		xs := make([]string, n)
		for i := range xs {
			xs[i] = strconv.FormatInt(int64(r.Uint64()), 10)
		}
		check(xs)
	}
	for i := 0; i < 1000; i++ {
		xs := make([]string, r.Intn(257))
		for j := range xs {
			xs[j] = strconv.FormatInt(int64(r.Uint64()), 10)
		}
		check(xs)
	}
}

func BenchmarkTypedIntsText(b *testing.B) {
	for _, n := range []int{0, 1, 4, 16, 256} {
		xs := make([]string, n)
		for i := range xs {
			xs[i] = strconv.FormatInt(9007199254740993+int64(i), 10)
		}
		want := oldTypedIntsText(xs)
		for _, tc := range []struct {
			name string
			fn   func([]string) string
		}{{"before", oldTypedIntsText}, {"after", typedIntsText}} {
			b.Run(fmt.Sprintf("n%d/%s", n, tc.name), func(b *testing.B) {
				b.ReportAllocs()
				for i := 0; i < b.N; i++ {
					if tc.fn(xs) != want {
						b.Fatal("output changed")
					}
				}
			})
		}
	}
}
