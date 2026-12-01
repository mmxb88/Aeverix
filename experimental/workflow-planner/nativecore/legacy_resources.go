package core

import (
	"bufio"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// Legacy support is intentionally limited to the usual full-root Linux v1
// mounts. Never infer missing controllers, hidden ancestors or hybrid limits.
const legacyMemoryRoot = "/sys/fs/cgroup/memory"

func legacyCPUPath(p string) bool {
	return p == "/sys/fs/cgroup/cpu" || p == "/sys/fs/cgroup/cpu,cpuacct" || p == "/sys/fs/cgroup/cpuacct,cpu"
}

func legacyMounts(r io.Reader) (cpu, memory string) {
	limited := &io.LimitedReader{R: r, N: maxMountInfoBytes + 1}
	scan := bufio.NewScanner(limited)
	var buf [4096]byte
	scan.Buffer(buf[:], maxMountInfoLine)
	for scan.Scan() {
		f := strings.Fields(scan.Text())
		if len(f) < 10 || f[len(f)-4] != "-" {
			return "", ""
		}
		p, fs := f[4], f[len(f)-3]
		if fs == "cgroup2" || strings.HasPrefix(p, legacyMemoryRoot+"/") || strings.HasPrefix(p, "/sys/fs/cgroup/cpu/") || strings.HasPrefix(p, "/sys/fs/cgroup/cpu,cpuacct/") || strings.HasPrefix(p, "/sys/fs/cgroup/cpuacct,cpu/") {
			return "", ""
		}
		if fs != "cgroup" {
			if legacyCPUPath(p) || p == legacyMemoryRoot {
				return "", ""
			}
			continue
		}
		var hasCPU, hasMemory bool
		for _, option := range strings.Split(f[len(f)-1], ",") {
			hasCPU = hasCPU || option == "cpu"
			hasMemory = hasMemory || option == "memory"
		}
		if hasCPU {
			if cpu != "" || !legacyCPUPath(p) || f[3] != "/" || hasMemory {
				return "", ""
			}
			cpu = p
		} else if legacyCPUPath(p) {
			return "", ""
		}
		if hasMemory {
			if memory != "" || p != legacyMemoryRoot || f[3] != "/" {
				return "", ""
			}
			memory = p
		} else if p == legacyMemoryRoot {
			return "", ""
		}
	}
	if scan.Err() != nil || limited.N <= 0 || cpu == "" || memory == "" {
		return "", ""
	}
	return cpu, memory
}

func legacyMembership(raw string) (cpu, memory string) {
	for raw != "" {
		var line string
		line, raw, _ = strings.Cut(raw, "\n")
		id, rest, ok := strings.Cut(line, ":")
		controllers, path, ok2 := strings.Cut(rest, ":")
		if !ok || !ok2 || id == "0" || controllers == "" || !filepath.IsAbs(path) || filepath.Clean(path) != path || strings.ContainsAny(path, "\\\x00\r\t") {
			return "", ""
		}
		if n, err := number(id); err != nil || n == 0 {
			return "", ""
		}
		for _, c := range strings.Split(controllers, ",") {
			switch c {
			case "cpu":
				if cpu != "" {
					return "", ""
				}
				cpu = path
			case "memory":
				if memory != "" {
					return "", ""
				}
				memory = path
			}
		}
	}
	if cpu == "" || memory == "" {
		return "", ""
	}
	return cpu, memory
}

func readLegacyResources(cpuRoot, memoryRoot, cpuRel, memoryRel string, cpus int, read func(string) (string, error)) ResourceSample {
	fallback := ResourceSample{CPUs: 1}
	if !legacyCPUPath(cpuRoot) || memoryRoot != legacyMemoryRoot || !filepath.IsAbs(cpuRel) || !filepath.IsAbs(memoryRel) || filepath.Clean(cpuRel) != cpuRel || filepath.Clean(memoryRel) != memoryRel {
		return fallback
	}
	s := ResourceSample{CPUs: max(1, min(cpus, MaxSchedulerWorkers))}
	for dir := filepath.Join(cpuRoot, cpuRel); ; dir = filepath.Dir(dir) {
		quota, e := read(filepath.Join(dir, "cpu.cfs_quota_us"))
		period, e2 := read(filepath.Join(dir, "cpu.cfs_period_us"))
		if e != nil || e2 != nil {
			return fallback
		}
		p, e := number(period)
		if e != nil || p == 0 {
			return fallback
		}
		if quota != "-1" {
			q, e := number(quota)
			if e != nil || q == 0 {
				return fallback
			}
			s.CPUs = min(s.CPUs, int(min(max(q/p, 1), uint64(MaxSchedulerWorkers))))
		}
		if dir == cpuRoot {
			break
		}
	}
	for dir := filepath.Join(memoryRoot, memoryRel); ; dir = filepath.Dir(dir) {
		hierarchy, e := read(filepath.Join(dir, "memory.use_hierarchy"))
		limit, e2 := read(filepath.Join(dir, "memory.limit_in_bytes"))
		usage, e3 := read(filepath.Join(dir, "memory.usage_in_bytes"))
		if e != nil || e2 != nil || e3 != nil || hierarchy != "1" {
			return fallback
		}
		cap, e := number(limit)
		used, e2 := number(usage)
		if e != nil || e2 != nil {
			return fallback
		}
		// Linux 64-bit unlimited values are near LONG_MAX, rounded to pages.
		// Treat very large values as unknown, never as available host memory.
		if cap < 1<<60 {
			head := uint64(0)
			if cap > used {
				head = cap - used
			}
			if !s.MemoryKnown || head < s.Headroom {
				s.Headroom, s.MemoryKnown = head, true
			}
		}
		if dir == memoryRoot {
			break
		}
	}
	if !s.MemoryKnown {
		return fallback
	}
	return s
}

func legacySystemResources(cpus int) ResourceSample {
	fallback := ResourceSample{CPUs: 1}
	if strconv.IntSize != 64 {
		return fallback
	}
	f, err := os.Open("/proc/self/mountinfo")
	if err != nil {
		return fallback
	}
	defer f.Close()
	cpuRoot, memoryRoot := legacyMounts(f)
	if cpuRoot == "" {
		return fallback
	}
	raw, err := smallRead("/proc/self/cgroup")
	if err != nil {
		return fallback
	}
	cpuRel, memoryRel := legacyMembership(raw)
	if cpuRel == "" {
		return fallback
	}
	return readLegacyResources(cpuRoot, memoryRoot, cpuRel, memoryRel, cpus, smallRead)
}
