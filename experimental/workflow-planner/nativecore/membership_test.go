package core

import (
	"strings"
	"testing"
)

func TestUnifiedMembership(t *testing.T) {
	for _, tc := range []struct{ name, input, want string }{
		{"root", "0::/", "/"},
		{"nested", "0::/team/work", "/team/work"},
		{"hybrid", "2:cpu:/legacy\n0::/team\n3:memory:/legacy", "/team"},
		{"colon", "0::/team:a", "/team:a"},
		{"duplicate", "0::/one\n0::/two", ""},
		{"duplicate-same", "0::/one\n0::/one", ""},
		{"invalid-then-valid", "0::relative\n0::/", ""},
		{"controller", "0:cpu:/", ""},
		{"relative", "0::team", ""},
		{"traversal", "0::/team/../other", ""},
		{"escaped", `0::/team\040other`, ""},
		{"nul", "0::/team\x00other", ""},
		{"cr", "0::/team\rother", ""},
		{"tab", "0::/team\tother", ""},
		{"malformed", "0::/\nbad", ""},
		{"v1-only", "2:cpu:/", ""},
		{"empty", "", ""},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if got := unifiedMembership(tc.input); got != tc.want {
				t.Fatalf("got %q want %q", got, tc.want)
			}
		})
	}
}

func TestCPUFieldParity(t *testing.T) {
	for _, raw := range []string{"100000 100000", "max 100000", "  200000\t100000\n", "400000\u2003100000", "", "max", "max 1 extra", "1 0", "0 1", "-1 1", "18446744073709551615 1"} {
		f := strings.Fields(raw)
		a, b := nextMetricField(raw)
		c, d := nextMetricField(b)
		if len(f) == 2 && (a != f[0] || c != f[1] || strings.TrimSpace(d) != "") {
			t.Fatal(raw, a, c, d)
		}
		_, err := cpuLimit(raw, 4)
		valid := len(f) == 2
		if valid {
			p, e := number(f[1])
			valid = e == nil && p > 0
			if f[0] != "max" {
				q, e := number(f[0])
				valid = valid && e == nil && q > 0
			}
		}
		if (err == nil) != valid {
			t.Fatal(raw, err)
		}
	}
}
