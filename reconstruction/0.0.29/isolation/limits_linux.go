//go:build linux

package isolation

import "syscall"

func limitsInstalled() bool {
	for _, x := range []struct {
		resource int
		max      uint64
	}{{syscall.RLIMIT_AS, MaxAddressSpace}, {syscall.RLIMIT_CPU, CPUSeconds}, {syscall.RLIMIT_CORE, 0}, {syscall.RLIMIT_NOFILE, 64}} {
		var l syscall.Rlimit
		if syscall.Getrlimit(x.resource, &l) != nil || l.Cur > x.max || l.Max > x.max {
			return false
		}
	}
	return true
}
