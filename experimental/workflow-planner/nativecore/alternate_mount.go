package core

import (
	"bufio"
	"io"
	"os"
	"path/filepath"
	"strings"
)

// alternateCgroupMount accepts only a single full-hierarchy cgroup2 mount.
// A second pass rejects overmounts and nested mounts in that hierarchy.
// Escaped paths and partial hierarchy mounts remain unsupported.
func alternateCgroupMount(path string) string {
	f, err := os.Open(path)
	if err != nil {
		return ""
	}
	defer f.Close()
	return discoverAlternateMount(f)
}

func discoverAlternateMount(r io.ReadSeeker) string {
	root := ""
	walk := func(visit func([]string) bool) bool {
		limited := &io.LimitedReader{R: r, N: maxMountInfoBytes + 1}
		scanner := bufio.NewScanner(limited)
		var buf [4096]byte
		scanner.Buffer(buf[:], maxMountInfoLine)
		for scanner.Scan() {
			f := strings.Fields(scanner.Text())
			if len(f) < 10 || f[len(f)-4] != "-" || !visit(f) {
				return false
			}
		}
		return scanner.Err() == nil && limited.N > 0
	}
	if !walk(func(f []string) bool {
		if f[len(f)-3] != "cgroup2" {
			return true
		}
		p := f[4]
		if root != "" || f[3] != "/" || p == "/" || p == "/sys/fs/cgroup" || !filepath.IsAbs(p) || filepath.Clean(p) != p || strings.Contains(p, "\\") {
			return false
		}
		root = p
		return true
	}) || root == "" {
		return ""
	}
	if _, err := r.Seek(0, io.SeekStart); err != nil {
		return ""
	}
	matches := 0
	if !walk(func(f []string) bool {
		p := f[4]
		if p == root {
			matches++
			return matches == 1 && f[3] == "/" && f[len(f)-3] == "cgroup2"
		}
		return !strings.HasPrefix(p, root+"/") && p != "/sys/fs/cgroup"
	}) || matches != 1 {
		return ""
	}
	return root
}
