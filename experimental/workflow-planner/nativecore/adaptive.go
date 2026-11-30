package core

import (
	"errors"
	"io"
	"os"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"time"
)

// ResourceSample is a planning observation, not a resource reservation.
// Headroom is the smallest visible finite cgroup memory headroom, in bytes.
type ResourceSample struct {
	CPUs        int
	Headroom    uint64
	MemoryKnown bool
}

const workerAllowance = uint64(32 << 20)

// AdaptiveWorkers uses one worker when evidence is incomplete or headroom is
// low, reserving a planning allowance of 32 MiB in addition to 32 MiB/worker.
// It never interrupts running jobs, rejects no jobs based on pressure alone,
// and imposes no physical RAM or CPU usage limit.
func AdaptiveWorkers(s ResourceSample) int {
	if s.CPUs < 1 || !s.MemoryKnown || s.Headroom < 2*workerAllowance {
		return 1
	}
	return min(s.CPUs, int(min(s.Headroom/workerAllowance-1, uint64(MaxSchedulerWorkers))))
}

// WorkerLimit reports the current dispatch ceiling, not the number of live goroutines.
func (s *Scheduler) WorkerLimit() int { s.mu.Lock(); defer s.mu.Unlock(); return s.limit }
func (s *Scheduler) SetWorkerLimit(n int) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.closed {
		return ErrSchedulerClosed
	}
	if n < 1 || n > s.maxWorkers {
		return errors.New("invalid worker limit")
	}
	s.limit = n
	s.cond.Broadcast()
	return nil
}

// NewAdaptiveScheduler samples visible cgroup v2 limits and memory usage every
// 250ms. Unknown evidence (including non-Linux hosts) falls back to one worker.
// It keeps four goroutines but gates FIFO dequeue; shrinking drains active work.
func NewAdaptiveScheduler() (*Scheduler, error) {
	return newAdaptiveScheduler(SystemResources, 250*time.Millisecond)
}
func newAdaptiveScheduler(sample func() ResourceSample, interval time.Duration) (*Scheduler, error) {
	s, e := NewScheduler(MaxSchedulerWorkers)
	if e != nil {
		return nil, e
	}
	_ = s.SetWorkerLimit(AdaptiveWorkers(sample()))
	s.stopMonitor = make(chan struct{})
	s.monitor.Add(1)
	go func() {
		defer s.monitor.Done()
		t := time.NewTicker(interval)
		defer t.Stop()
		for {
			select {
			case <-s.stopMonitor:
				return
			case <-t.C:
				if s.SetWorkerLimit(AdaptiveWorkers(sample())) != nil {
					return
				}
			}
		}
	}()
	return s, nil
}

func smallRead(path string) (string, error) {
	f, e := os.Open(path)
	if e != nil {
		return "", e
	}
	defer f.Close()
	// A stack buffer avoids ReadAll's growing heap buffers and LimitReader.
	// Read until EOF: procfs may report size zero and return short reads.
	var buf [8193]byte
	used := 0
	for used < len(buf) {
		n, err := f.Read(buf[used:])
		used += n
		if err == io.EOF {
			break
		}
		if err != nil {
			return "", err
		}
		if n == 0 {
			return "", io.ErrNoProgress
		}
	}
	if used > 8192 {
		return "", errors.New("resource file too large")
	}
	return strings.TrimSpace(string(buf[:used])), nil
}
func number(s string) (uint64, error) { return strconv.ParseUint(s, 10, 64) }
func cpuLimit(raw string, current int) (int, error) {
	f := strings.Fields(raw)
	if len(f) != 2 {
		return 0, errors.New("cpu.max format")
	}
	p, e := number(f[1])
	if e != nil || p == 0 {
		return 0, errors.New("cpu.max period")
	}
	if f[0] == "max" {
		return current, nil
	}
	q, e := number(f[0])
	if e != nil || q == 0 {
		return 0, errors.New("cpu.max quota")
	}
	return min(current, int(min(max(q/p, 1), uint64(MaxSchedulerWorkers)))), nil
}

// SystemResources supports a conventional cgroup v2 mount at /sys/fs/cgroup
// rooted at / in the visible mount namespace. Hidden ancestor limits, cgroup v1,
// and other mounts are not inferred. No host memory or CPU utilization claim.
func SystemResources() ResourceSample {
	fallback := ResourceSample{CPUs: 1}
	if runtime.GOOS != "linux" {
		return fallback
	}
	// mountinfo can be larger than the bounded cgroup files; scan via bounded read.
	mounts, e := smallRead("/proc/self/mountinfo")
	if e != nil {
		return fallback
	}
	mounted := false
	for _, line := range strings.Split(mounts, "\n") {
		f := strings.Fields(line)
		if len(f) > 8 && f[3] == "/" && f[4] == "/sys/fs/cgroup" && strings.Contains(line, " - cgroup2 ") {
			mounted = true
		}
	}
	if !mounted {
		return fallback
	}
	cg, e := smallRead("/proc/self/cgroup")
	if e != nil {
		return fallback
	}
	var rel string
	for _, line := range strings.Split(cg, "\n") {
		if strings.HasPrefix(line, "0::/") {
			rel = strings.TrimPrefix(line, "0::")
		}
	}
	if rel == "" || filepath.Clean(rel) != rel {
		return fallback
	}
	return readResources("/sys/fs/cgroup", rel, runtime.GOMAXPROCS(0), smallRead)
}
func readResources(root, rel string, cpus int, read func(string) (string, error)) ResourceSample {
	fallback := ResourceSample{CPUs: 1}
	s := ResourceSample{CPUs: max(1, min(cpus, MaxSchedulerWorkers))}
	for dir := filepath.Join(root, rel); ; dir = filepath.Dir(dir) {
		if dir != root && !strings.HasPrefix(dir, root+string(os.PathSeparator)) {
			return fallback
		}
		raw, e := read(filepath.Join(dir, "cpu.max"))
		if e != nil {
			return fallback
		}
		s.CPUs, e = cpuLimit(raw, s.CPUs)
		if e != nil {
			return fallback
		}
		cur, e := read(filepath.Join(dir, "memory.current"))
		if e != nil {
			return fallback
		}
		used, e := number(cur)
		if e != nil {
			return fallback
		}
		for _, name := range []string{"memory.max", "memory.high"} {
			raw, e := read(filepath.Join(dir, name))
			if e != nil {
				return fallback
			}
			if raw == "max" {
				continue
			}
			limit, e := number(raw)
			if e != nil {
				return fallback
			}
			head := uint64(0)
			if limit > used {
				head = limit - used
			}
			if !s.MemoryKnown || head < s.Headroom {
				s.Headroom = head
				s.MemoryKnown = true
			}
		}
		if dir == root {
			break
		}
	}
	return s
}
