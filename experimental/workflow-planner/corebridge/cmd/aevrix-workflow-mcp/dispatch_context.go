package main

import (
	"context"

	"github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge"
)

func (s *session) dispatchContext(ctx context.Context) context.Context {
	if !s.adaptiveDispatch || s.policy.Workers <= 1 {
		return ctx
	}
	return corebridge.WithAdaptiveDispatch(ctx, s.resourceSample)
}
