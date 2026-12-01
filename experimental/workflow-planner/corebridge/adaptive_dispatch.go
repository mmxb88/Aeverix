package corebridge

import (
	"context"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// WithAdaptiveDispatch attaches a trusted, optional resource sampler to a
// workflow context. It does not sample immediately. The planner resamples
// only before batches with multiple remaining tasks; a nil sampler preserves
// the supplied context. Initial admission remains the caller's responsibility.
func WithAdaptiveDispatch(ctx context.Context, sample func() core.ResourceSample) context.Context {
	if sample == nil {
		return ctx
	}
	return workflow.WithWorkerLimit(ctx, func() int {
		return core.AdaptiveWorkers(sample())
	})
}
