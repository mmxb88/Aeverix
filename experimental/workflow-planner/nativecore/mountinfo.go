package core

import (
	"bufio"
	"errors"
	"io"
	"os"
	"strings"
)

const maxMountInfoBytes = 1 << 20
const maxMountInfoLine = 64 << 10

// Keep the existing small-file path. Only oversized mount tables need the
// bounded streaming fallback; ordinary cgroup metric files remain capped at 8 KiB.
func hasConventionalCgroupMount(path string) bool {
	raw, err := smallRead(path)
	if err == nil {
		found := false
		for _, line := range strings.Split(raw, "\n") {
			if !checkMountLine(line, &found) {
				return false
			}
		}
		return found
	}
	if !errors.Is(err, errResourceFileTooLarge) {
		return false
	}
	f, err := os.Open(path)
	if err != nil {
		return false
	}
	defer f.Close()
	return scanConventionalMount(f)
}

// A complete scan is required, including after the first match, so truncation
// and ambiguous mounts cannot silently become positive resource evidence.
func scanConventionalMount(r io.Reader) bool {
	limited := &io.LimitedReader{R: r, N: maxMountInfoBytes + 1}
	scanner := bufio.NewScanner(limited)
	var buf [4096]byte
	scanner.Buffer(buf[:], maxMountInfoLine)
	found := false
	for scanner.Scan() {
		if !checkMountLine(scanner.Text(), &found) {
			return false
		}
	}
	return found && scanner.Err() == nil && limited.N > 0
}

// Mountinfo uses space-separated fields; whitespace in paths is escaped by
// the kernel. Keep only the fields needed for the decision, without a slice
// allocation per line. Reject nested mounts even when they precede the root.
func checkMountLine(line string, found *bool) bool {
	var root, point string
	var tail [4]string
	n := 0
	for line != "" {
		var field string
		field, line, _ = strings.Cut(line, " ")
		if field == "" {
			continue
		}
		if n == 3 {
			root = field
		} else if n == 4 {
			point = field
		}
		tail[n%4] = field
		n++
	}
	if n < 10 || tail[n%4] != "-" {
		return false
	}
	if strings.HasPrefix(point, "/sys/fs/cgroup/") {
		return false
	}
	if point != "/sys/fs/cgroup" {
		return true
	}
	if *found || root != "/" || tail[(n+1)%4] != "cgroup2" {
		return false
	}
	*found = true
	return true
}
