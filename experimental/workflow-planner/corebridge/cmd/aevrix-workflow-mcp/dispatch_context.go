package main

import (
	"context"

	"github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge"
)

func (s *session) dispatchContext(ctx context.Context) context.Context {
	if s.adaptiveDispatch && s.policy.Workers > 1 {
		ctx = corebridge.WithAdaptiveDispatch(ctx, s.resourceSample)
	}
	if s.boundCache != nil {
		ctx = corebridge.WithBoundWorkflowCache(ctx, s.boundCache)
	}
	return ctx
}
