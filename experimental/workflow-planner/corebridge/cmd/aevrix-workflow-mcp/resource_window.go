package main

import (
	"time"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

const maxResourceWindow = 100 * time.Millisecond

// resourceWindow belongs to one serial local MCP session. Admission and
// dispatch callbacks run serially, never in task workers. The interval bounds
// reuse age from observation start, not response time or hard memory usage.
// New pressure may be missed until the next fresh read. No background work.
type resourceWindow struct {
	sample   func() core.ResourceSample
	now      func() time.Time
	interval time.Duration
	at       time.Time
	last     core.ResourceSample
	sequence uint64
}

func (w *resourceWindow) read() core.ResourceSample {
	start := w.now()
	if w.sequence != 0 && !start.Before(w.at) && start.Sub(w.at) < w.interval {
		return w.last
	}
	w.last = w.sample()
	w.at = start
	w.sequence++
	return w.last
}
