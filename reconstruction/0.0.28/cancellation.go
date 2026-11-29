package core

import (
	"context"
	"errors"
	"time"
)

const MaxTimeoutMS = 60000
const MaxMCPTimeoutMS = 1000

// ExecutionContext is for validated host durations. Zero means no additional deadline.
func ExecutionContext(parent context.Context, milliseconds int) (context.Context, context.CancelFunc) {
	if milliseconds == 0 {
		return context.WithCancel(parent)
	}
	return context.WithTimeout(parent, time.Duration(milliseconds)*time.Millisecond)
}

// Check the clock as well as cancellation: a timer goroutine may not have run yet.
// Parsing, cache mutex acquisition and individual operations are not preemptible.
func executionErr(ctx context.Context) error {
	if ctx == nil {
		return errors.New("nil context")
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	if deadline, ok := ctx.Deadline(); ok && !time.Now().Before(deadline) {
		return context.DeadlineExceeded
	}
	return nil
}
