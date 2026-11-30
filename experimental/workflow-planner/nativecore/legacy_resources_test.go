package core

import (
	"errors"
	"path/filepath"
	"strings"
	"testing"
)

const legacyCPU = "/sys/fs/cgroup/cpu,cpuacct"
const cpuMount = "10 1 0:10 / /sys/fs/cgroup/cpu,cpuacct rw - cgroup cgroup rw,cpu,cpuacct\n"
const memoryMount = "11 1 0:11 / /sys/fs/cgroup/memory rw - cgroup cgroup rw,memory\n"

func TestLegacyMounts(t *testing.T) {
	for _, tc := range []struct {
		name, raw string
		ok        bool
	}{
		{"valid", cpuMount + memoryMount, true},
		{"cpu-only", cpuMount, false},
		{"memory-only", memoryMount, false},
		{"duplicate", cpuMount + cpuMount + memoryMount, false},
		{"hybrid", cpuMount + memoryMount + goodMount, false},
		{"partial", strings.Replace(cpuMount, " / /sys", " /team /sys", 1) + memoryMount, false},
		{"nested", cpuMount + memoryMount + strings.Replace(otherMount, "/other", legacyCPU+"/team", 1), false},
		{"overmount", cpuMount + memoryMount + strings.Replace(otherMount, "/other", legacyMemoryRoot, 1), false},
		{"wrong-controller", strings.Replace(cpuMount, "rw,cpu,cpuacct", "rw,cpuacct", 1) + memoryMount, false},
		{"malformed", cpuMount + memoryMount + "bad", false},
		{"oversize", cpuMount + memoryMount + strings.Repeat(otherMount, maxMountInfoBytes/len(otherMount)+1), false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			c, m := legacyMounts(strings.NewReader(tc.raw))
			if tc.ok {
				if c != legacyCPU || m != legacyMemoryRoot {
					t.Fatal(c, m)
				}
			} else if c != "" || m != "" {
				t.Fatal(c, m)
			}
		})
	}
}
func TestLegacyMembership(t *testing.T) {
	for _, tc := range []struct {
		name, raw string
		ok        bool
	}{
		{"valid", "2:cpu,cpuacct:/team\n3:memory:/group", true},
		{"hybrid", "2:cpu,cpuacct:/team\n3:memory:/group\n0::/", false},
		{"duplicate", "2:cpu:/team\n3:memory:/group\n4:cpu:/other", false},
		{"traversal", "2:cpu:/team/../other\n3:memory:/group", false},
		{"relative", "2:cpu:team\n3:memory:/group", false},
		{"missing", "2:cpu:/team", false},
		{"bad-id", "x:cpu:/team\n3:memory:/group", false},
		{"escaped", "2:cpu:/team\\040x\n3:memory:/group", false},
	} {
		t.Run(tc.name, func(t *testing.T) {
			c, m := legacyMembership(tc.raw)
			if tc.ok {
				if c != "/team" || m != "/group" {
					t.Fatal(c, m)
				}
			} else if c != "" || m != "" {
				t.Fatal(c, m)
			}
		})
	}
}
func TestLegacyResourceLimits(t *testing.T) {
	for _, tc := range []struct {
		name, path, value string
		want              ResourceSample
	}{
		{"normal", "", "", ResourceSample{2, 96 << 20, true}},
		{"parent-pressure", legacyMemoryRoot + "/memory.usage_in_bytes", "250000000", ResourceSample{2, 18435456, true}},
		{"over-limit", legacyMemoryRoot + "/group/memory.usage_in_bytes", "210000000", ResourceSample{2, 0, true}},
		{"no-hierarchy", legacyMemoryRoot + "/memory.use_hierarchy", "0", ResourceSample{CPUs: 1}},
		{"bad-period", legacyCPU + "/cpu.cfs_period_us", "0", ResourceSample{CPUs: 1}},
		{"bad-quota", legacyCPU + "/team/cpu.cfs_quota_us", "-2", ResourceSample{CPUs: 1}},
		{"missing", legacyMemoryRoot + "/group/memory.usage_in_bytes", "MISSING", ResourceSample{CPUs: 1}},
		{"invalid-limit", legacyMemoryRoot + "/memory.limit_in_bytes", "bad", ResourceSample{CPUs: 1}},
		{"unlimited-leaf", legacyMemoryRoot + "/group/memory.limit_in_bytes", "9223372036854771712", ResourceSample{2, 96 << 20, true}},
		{"all-unlimited", "all-unlimited", "9223372036854771712", ResourceSample{CPUs: 1}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			m := map[string]string{}
			for _, d := range []string{legacyCPU, legacyCPU + "/team"} {
				m[filepath.Join(d, "cpu.cfs_quota_us")] = "-1"
				m[filepath.Join(d, "cpu.cfs_period_us")] = "100000"
			}
			m[legacyCPU+"/cpu.cfs_quota_us"] = "250000"
			for _, d := range []string{legacyMemoryRoot, legacyMemoryRoot + "/group"} {
				m[filepath.Join(d, "memory.use_hierarchy")] = "1"
				m[filepath.Join(d, "memory.limit_in_bytes")] = "268435456"
				m[filepath.Join(d, "memory.usage_in_bytes")] = "167772160"
			}
			m[legacyMemoryRoot+"/group/memory.limit_in_bytes"] = "201326592"
			m[legacyMemoryRoot+"/group/memory.usage_in_bytes"] = "100663296"
			if tc.path == "all-unlimited" {
				m[legacyMemoryRoot+"/memory.limit_in_bytes"] = tc.value
				m[legacyMemoryRoot+"/group/memory.limit_in_bytes"] = tc.value
			} else if tc.path != "" {
				m[tc.path] = tc.value
			}
			read := func(p string) (string, error) {
				if s, ok := m[p]; ok && s != "MISSING" {
					return s, nil
				}
				return "", errors.New("missing")
			}
			if got := readLegacyResources(legacyCPU, legacyMemoryRoot, "/team", "/group", 4, read); got != tc.want {
				t.Fatal(got, tc.want)
			}
		})
	}
}
