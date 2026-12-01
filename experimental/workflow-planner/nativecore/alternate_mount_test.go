package core

import (
	"strings"
	"testing"
)

func TestAlternateCgroupMount(t *testing.T) {
	mount := strings.Replace(goodMount, "/sys/fs/cgroup", "/run/cgroups", 1)
	large := strings.Repeat(otherMount, 300)
	for _, tc := range []struct{ name, raw, want string }{
		{"alternate", mount, "/run/cgroups"},
		{"large", large + mount, "/run/cgroups"},
		{"none", otherMount, ""},
		{"conventional", goodMount, ""},
		{"ambiguous", mount + goodMount, ""},
		{"partial", strings.Replace(mount, " / /run", " /team /run", 1), ""},
		{"overmount", mount + strings.Replace(otherMount, "/other", "/run/cgroups", 1), ""},
		{"nested", mount + strings.Replace(otherMount, "/other", "/run/cgroups/team", 1), ""},
		{"conventional-conflict", mount + strings.Replace(otherMount, "/other", "/sys/fs/cgroup", 1), ""},
		{"escaped", strings.Replace(mount, "/run/cgroups", `/run/cgroup\040space`, 1), ""},
		{"traversal", strings.Replace(mount, "/run/cgroups", "/run/../cgroups", 1), ""},
		{"relative", strings.Replace(mount, "/run/cgroups", "run/cgroups", 1), ""},
		{"root", strings.Replace(mount, "/run/cgroups", "/", 1), ""},
		{"malformed", mount + "bad", ""},
		{"too-large", mount + strings.Repeat(otherMount, maxMountInfoBytes/len(otherMount)+1), ""},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if got := discoverAlternateMount(strings.NewReader(tc.raw)); got != tc.want {
				t.Fatalf("got %q want %q", got, tc.want)
			}
		})
	}
}
