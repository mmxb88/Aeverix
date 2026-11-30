package main

import (
	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// policyForCall samples once before planning a validated workflow request.
// The configured host policy is immutable; resource evidence can only lower
// its worker ceiling. Fuel, output budgets and permissions are unchanged.
// The chosen limit stays fixed for this workflow; no physical RAM guarantee.
func (s *session) policyForCall() workflow.Policy {
	p := s.policy
	if s.resourceSample != nil && p.Workers > 1 {
		p.Workers = min(p.Workers, core.AdaptiveWorkers(s.resourceSample()))
	}
	return p
}
