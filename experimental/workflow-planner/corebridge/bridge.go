// Package corebridge connects the experimental planner to the pinned 0.0.29 core.
package corebridge

import (
	"context"
	"errors"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

type Backend struct{}

func (Backend) Check(p workflow.Program, policy workflow.Policy) error {
	if err := core.Authorize(p.Code, core.Permissions{AllowEmit: policy.AllowEmit}); err != nil {
		return err
	}
	if _, err := core.Check(p.Code); err != nil {
		return err
	}
	limits := core.DefaultLimits(p.Fuel)
	limits.OutputBytes = policy.OutputBytes
	return limits.Validate()
}

func (b Backend) RunWave(ctx context.Context, ps []workflow.Program, policy workflow.Policy) ([]workflow.Outcome, error) {
	if ctx == nil || len(ps) == 0 || len(ps) > policy.Workers || len(ps) > workflow.MaxWorkers {
		return nil, errors.New("invalid wave")
	}
	jobs := make([]core.LimitedJob, len(ps))
	for i, p := range ps {
		if err := b.Check(p, policy); err != nil {
			return nil, err
		}
		limits := core.DefaultLimits(p.Fuel)
		limits.OutputBytes = policy.OutputBytes
		jobs[i] = core.LimitedJob{Code: p.Code, Limits: limits}
	}
	s, err := core.NewScheduler(len(jobs))
	if err != nil {
		return nil, err
	}
	defer s.Close()
	result, err := s.RunBatchWithLimits(ctx, jobs)
	if err != nil {
		return nil, err
	}
	out := make([]workflow.Outcome, len(result))
	for i, r := range result {
		out[i] = workflow.Outcome{Output: r.Result.Output, Steps: r.Result.Steps, Err: r.Err}
	}
	return out, nil
}

var _ workflow.Backend = Backend{}
