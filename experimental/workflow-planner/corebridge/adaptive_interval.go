package corebridge

import (
	"context"
	"errors"
	"sync"
	"time"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// MaxDispatchSampleInterval bounds the optional reuse window, not the time
// between dispatch boundaries or the response time of a running task.
const MaxDispatchSampleInterval = 100 * time.Millisecond

// WithAdaptiveDispatchInterval optionally reuses a worker recommendation for
// at most interval from the start of its sample. Zero preserves fresh sampling.
// Create a new context for every workflow; never reuse it across requests.
// Initial admission is separate and remains fresh. The trusted host alone
// chooses the interval. Cached observations may miss new pressure; this is
// not a resource reservation or a hard memory limit. No background goroutine.
func WithAdaptiveDispatchInterval(ctx context.Context, sample func() core.ResourceSample, interval time.Duration) (context.Context, error) {
	if ctx == nil || interval < 0 || interval > MaxDispatchSampleInterval {
		return nil, errors.New("invalid adaptive dispatch interval")
	}
	if interval == 0 || sample == nil {
		return WithAdaptiveDispatch(ctx, sample), nil
	}
	return workflow.WithWorkerLimit(ctx, intervalWorkerLimit(sample, interval, time.Now)), nil
}

func intervalWorkerLimit(sample func() core.ResourceSample, interval time.Duration, now func() time.Time) func() int {
	var mu sync.Mutex
	var sampledAt time.Time
	var valid bool
	var workers int
	return func() int {
		mu.Lock()
		defer mu.Unlock()
		start := now()
		if valid && !start.Before(sampledAt) && start.Sub(sampledAt) < interval {
			return workers
		}
		workers = core.AdaptiveWorkers(sample())
		sampledAt, valid = start, true
		return workers
	}
}
