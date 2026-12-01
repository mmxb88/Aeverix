package workflow

import "context"

type workerLimitKey struct{}

// WithWorkerLimit installs a trusted host callback for adaptive dispatch.
// Execute samples it serially before dispatch when more than one task remains
// in a logical wave. Values below one fall back to one; values above the
// planned width are capped. Already running work is never interrupted.
// Plan.Waves and per-task output allowances retain the original plan.
// The callback must be fast, nonblocking and safe for concurrent workflows
// if shared. It must not be supplied by untrusted agent input. A nil callback
// disables adaptation, including a limit inherited from a parent context.
func WithWorkerLimit(ctx context.Context, limit func() int) context.Context {
	return context.WithValue(ctx, workerLimitKey{}, limit)
}
