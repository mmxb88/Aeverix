package core

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const goodMount = "59 55 0:24 / /sys/fs/cgroup ro - cgroup2 cgroup2 rw\n"
const otherMount = "60 55 0:25 / /other ro - tmpfs tmpfs rw\n"

func TestConventionalMountTables(t *testing.T) {
	large := strings.Repeat(otherMount, 300)
	nested := strings.Replace(otherMount, "/other", "/sys/fs/cgroup/team", 1)
	for _, tc := range []struct {
		name, raw string
		want      bool
	}{
		{"ordinary", goodMount, true},
		{"large-before", large + goodMount, true},
		{"large-after", goodMount + large, true},
		{"no-match", large, false},
		{"duplicate", goodMount + goodMount, false},
		{"nested-before", nested + goodMount, false},
		{"nested-after", goodMount + nested, false},
		{"nested-large", goodMount + large + nested, false},
		{"prefix-sibling", goodMount + strings.Replace(otherMount, "/other", "/sys/fs/cgroup2", 1), true},
		{"optional-fields", strings.Replace(goodMount, "ro -", "ro shared:10 master:2 -", 1), true},
		{"wrong-fs", strings.Replace(goodMount, "- cgroup2", "- tmpfs", 1), false},
		{"hidden-ancestor", strings.Replace(goodMount, " / /sys", " /team /sys", 1), false},
		{"malformed-tail", goodMount + large + "bad", false},
		{"long-line", goodMount + strings.Repeat("x", maxMountInfoLine), false},
		{"total-cap", goodMount + strings.Repeat(otherMount, maxMountInfoBytes/len(otherMount)+1), false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			p := filepath.Join(t.TempDir(), "mountinfo")
			if err := os.WriteFile(p, []byte(tc.raw), 0600); err != nil {
				t.Fatal(err)
			}
			if got := hasConventionalCgroupMount(p); got != tc.want {
				t.Fatalf("got %v want %v", got, tc.want)
			}
		})
	}
	if hasConventionalCgroupMount(filepath.Join(t.TempDir(), "missing")) {
		t.Fatal("missing mount accepted")
	}
}
