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

// The separator precedes exactly three fields: filesystem, source, options.
func checkMountLine(line string, found *bool) bool {
	f := strings.Fields(line)
	if len(f) < 10 || f[len(f)-4] != "-" {
		return false
	}
	if f[4] != "/sys/fs/cgroup" {
		return true
	}
	if *found || f[3] != "/" || f[len(f)-3] != "cgroup2" {
		return false
	}
	*found = true
	return true
}
