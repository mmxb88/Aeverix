package corebridge

import (
	"context"

	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

type boundWorkflowCacheKey struct{}

// WithBoundWorkflowCache enables host-owned prepared-program reuse for typed
// and record workflows. Use a separate cache for each trust domain. A nil
// cache disables reuse. Input values, results and execution limits are never
// stored in the cache. The default is unchanged.
func WithBoundWorkflowCache(ctx context.Context, cache *core.BoundCache) context.Context {
	if ctx == nil {
		return nil
	}
	return context.WithValue(ctx, boundWorkflowCacheKey{}, cache)
}

func boundWorkflowCache(ctx context.Context) *core.BoundCache {
	if ctx == nil {
		return nil
	}
	c, _ := ctx.Value(boundWorkflowCacheKey{}).(*core.BoundCache)
	return c
}

func prepareWorkflowBound(cache *core.BoundCache, src string, types map[string]string, policy core.Permissions) (*core.BoundProgram, error) {
	if cache != nil {
		return cache.Get(src, types, policy)
	}
	return core.PrepareBound(src, types, policy)
}
