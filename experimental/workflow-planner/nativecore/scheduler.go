package core

import (
	"context"
	"errors"
	"runtime"
	"strings"
	"sync"
)

const (
	MaxBatchJobs              = 16
	MaxOutstandingJobs        = 32
	MaxBatchSourceBytes       = 256 << 10
	MaxOutstandingSourceBytes = 512 << 10
	MaxSchedulerWorkers       = 4
)

var ErrSchedulerBusy = errors.New("scheduler capacity exceeded")
var ErrSchedulerClosed = errors.New("scheduler closed")

// WorkerProfile is a static admission heuristic, not a RAM limit or live CPU monitor.
// The 32 MiB allowance per worker is a planning assumption, not a measured peak.
func WorkerProfile(cpu, memoryMiB int) (int, error) {
	if cpu < 1 || memoryMiB < 32 {
		return 0, errors.New("invalid resource profile")
	}
	return min(cpu, memoryMiB/32, MaxSchedulerWorkers), nil
}
func DefaultWorkers() int { n, _ := WorkerProfile(runtime.GOMAXPROCS(0), 128); return n }

type BatchJob struct {
	Code   string
	Budget int
}
type LimitedJob struct {
	Code   string
	Limits Limits
}
type BatchResult struct {
	Result             Result
	Err                error
	Sequence, Dispatch uint64
}
type queuedJob struct {
	job  LimitedJob
	ctx  context.Context
	done chan BatchResult
	seq  uint64
}

// Scheduler provides FIFO dispatch across atomically admitted batches. Completion
// order may differ with multiple workers. Results are returned in input order.
// Cancellation skips waiting jobs and running jobs stop cooperatively at instruction boundaries.
// Close drains admitted work, rejects new work, and waits for workers to exit.
// Callers must not modify the jobs slice until RunBatch returns.
type Scheduler struct {
	mu                               sync.Mutex
	cond                             *sync.Cond
	queue                            []queuedJob
	closed                           bool
	outstanding, sourceBytes, active int
	next, dispatched                 uint64
	workers                          sync.WaitGroup
	cache                            Cache
	limit, maxWorkers                int
	stopMonitor                      chan struct{}
	monitor                          sync.WaitGroup
	sharedBudget                     *sharedCacheBudget // opt-in owner; guarded by mu
}
type SchedulerStats struct {
	Outstanding, Queued, Active, SourceBytes int
	Dispatched                               uint64
}

func NewScheduler(workers int) (*Scheduler, error) {
	if workers < 1 || workers > MaxSchedulerWorkers {
		return nil, errors.New("invalid worker count")
	}
	s := &Scheduler{limit: workers, maxWorkers: workers}
	s.cond = sync.NewCond(&s.mu)
	s.workers.Add(workers)
	for i := 0; i < workers; i++ {
		go s.work()
	}
	return s, nil
}
func (s *Scheduler) Stats() SchedulerStats {
	s.mu.Lock()
	defer s.mu.Unlock()
	return SchedulerStats{s.outstanding, len(s.queue), s.active, s.sourceBytes, s.dispatched}
}
func (s *Scheduler) Close() {
	s.mu.Lock()
	if !s.closed {
		s.closed = true
		if s.sharedBudget != nil {
			// Lock order scheduler -> plain cache -> bound cache. Drain
			// admitted work; no new retention, including in-flight misses.
			s.limit = 1
			_ = s.sharedBudget.setCapacity(0, 0)
		}
		if s.stopMonitor != nil {
			close(s.stopMonitor)
		}
	}
	s.cond.Broadcast()
	s.mu.Unlock()
	s.workers.Wait()
	s.monitor.Wait()
}
func (s *Scheduler) RunBatch(ctx context.Context, jobs []BatchJob) ([]BatchResult, error) {
	if len(jobs) == 0 || len(jobs) > MaxBatchJobs {
		return nil, errors.New("invalid batch")
	}
	limited := make([]LimitedJob, len(jobs))
	for i, j := range jobs {
		limited[i] = LimitedJob{j.Code, DefaultLimits(j.Budget)}
	}
	return s.RunBatchWithLimits(ctx, limited)
}
func (s *Scheduler) RunBatchWithLimits(ctx context.Context, jobs []LimitedJob) ([]BatchResult, error) {
	if ctx == nil || len(jobs) == 0 || len(jobs) > MaxBatchJobs {
		return nil, errors.New("invalid batch")
	}
	size := 0
	for _, j := range jobs {
		if len(j.Code) > MaxBytes || j.Limits.Validate() != nil || j.Limits.OutputBytes > MaxBytes {
			return nil, errors.New("invalid job")
		}
		size += len(j.Code)
	}
	if size > MaxBatchSourceBytes {
		return nil, errors.New("batch source limit")
	}
	s.mu.Lock()
	if s.closed {
		s.mu.Unlock()
		return nil, ErrSchedulerClosed
	}
	if err := ctx.Err(); err != nil {
		s.mu.Unlock()
		return nil, err
	}
	if s.outstanding+len(jobs) > MaxOutstandingJobs || s.sourceBytes+size > MaxOutstandingSourceBytes || uint64(len(jobs)) > ^uint64(0)-s.next {
		s.mu.Unlock()
		return nil, ErrSchedulerBusy
	}
	done := make([]chan BatchResult, len(jobs))
	for i, j := range jobs {
		s.next++
		done[i] = make(chan BatchResult, 1)
		j.Code = strings.Clone(j.Code)
		s.queue = append(s.queue, queuedJob{j, ctx, done[i], s.next})
	}
	s.outstanding += len(jobs)
	s.sourceBytes += size
	s.cond.Broadcast()
	s.mu.Unlock()
	results := make([]BatchResult, len(jobs))
	for i, ch := range done {
		results[i] = <-ch
	}
	return results, nil
}
func (s *Scheduler) work() {
	defer s.workers.Done()
	for {
		s.mu.Lock()
		for (len(s.queue) == 0 || s.active >= s.limit) && !(s.closed && len(s.queue) == 0) {
			s.cond.Wait()
		}
		if len(s.queue) == 0 {
			s.mu.Unlock()
			return
		}
		j := s.queue[0]
		s.queue[0] = queuedJob{}
		s.queue = s.queue[1:]
		if len(s.queue) == 0 {
			s.queue = nil
		}
		s.active++
		s.dispatched++
		dispatch := s.dispatched
		s.mu.Unlock()
		r := BatchResult{Sequence: j.seq, Dispatch: dispatch}
		if e := j.ctx.Err(); e != nil {
			r.Err = e
		} else {
			r.Result, r.Err = s.cache.RunContext(j.ctx, j.job.Code, j.job.Limits)
		}
		s.mu.Lock()
		s.active--
		s.outstanding--
		s.sourceBytes -= len(j.job.Code)
		s.cond.Broadcast()
		s.mu.Unlock()
		j.done <- r
	}
}

// RunBatch is a convenient one-shot bounded parallel execution. For shared
// multi-agent admission, retain a Scheduler instead of creating one per agent.
func RunBatch(ctx context.Context, jobs []BatchJob, workers int) ([]BatchResult, error) {
	s, e := NewScheduler(workers)
	if e != nil {
		return nil, e
	}
	defer s.Close()
	return s.RunBatch(ctx, jobs)
}
