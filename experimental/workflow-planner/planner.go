// Package workflow plans bounded agent workflows without executing user code.
package workflow

import (
	"errors"
	"sort"
)

const MaxTasks = 32
const MaxDependencies = 16
const MaxWorkers = 4
const MaxTaskFuel = 1000000

type Task struct {
	ID        string
	DependsOn []string
	Fuel      int
}

type Plan struct {
	// Waves run in order; tasks in one wave may run concurrently. A wave is a barrier.
	Waves     [][]string
	TotalFuel int
}

var ErrInvalid = errors.New("invalid workflow")
var ErrBudget = errors.New("workflow fuel budget exceeded")
var ErrCycle = errors.New("workflow dependency cycle")

func validID(s string) bool {
	if len(s) == 0 || len(s) > 64 {
		return false
	}
	for i, c := range []byte(s) {
		if !(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || i > 0 && (c >= '0' && c <= '9' || c == '_' || c == '-')) {
			return false
		}
	}
	return true
}

// Build validates all tasks before returning any plan. Fuel is a sum of declared
// logical ceilings, not measured CPU, money, time, or a runtime enforcement mechanism.
// Equal input graphs yield equal plans regardless of input order. No host calls,
// language execution, dependency mutation, or goroutines occur here.
func Build(tasks []Task, workers, budget int) (Plan, error) {
	if len(tasks) == 0 || len(tasks) > MaxTasks || workers < 1 || workers > MaxWorkers || budget < 1 || budget > MaxTasks*MaxTaskFuel {
		return Plan{}, ErrInvalid
	}
	byID := make(map[string]Task, len(tasks))
	total := 0
	for _, t := range tasks {
		if !validID(t.ID) || t.Fuel < 1 || t.Fuel > MaxTaskFuel || len(t.DependsOn) > MaxDependencies {
			return Plan{}, ErrInvalid
		}
		if _, exists := byID[t.ID]; exists {
			return Plan{}, ErrInvalid
		}
		byID[t.ID] = t
		total += t.Fuel // bounded by MaxTasks*MaxTaskFuel
	}
	indegree := make(map[string]int, len(tasks))
	children := make(map[string][]string, len(tasks))
	for _, t := range tasks {
		seen := make(map[string]bool, len(t.DependsOn))
		indegree[t.ID] = len(t.DependsOn)
		for _, dep := range t.DependsOn {
			if _, exists := byID[dep]; !exists || dep == t.ID || seen[dep] {
				return Plan{}, ErrInvalid
			}
			seen[dep] = true
			children[dep] = append(children[dep], t.ID)
		}
	}
	if total > budget {
		return Plan{}, ErrBudget
	}
	ready := make([]string, 0, len(tasks))
	for id, degree := range indegree {
		if degree == 0 {
			ready = append(ready, id)
		}
	}
	result := Plan{TotalFuel: total}
	done := 0
	for len(ready) > 0 {
		sort.Strings(ready)
		n := min(workers, len(ready))
		wave := append([]string(nil), ready[:n]...)
		ready = ready[n:]
		result.Waves = append(result.Waves, wave)
		done += n
		for _, id := range wave {
			for _, child := range children[id] {
				indegree[child]--
				if indegree[child] == 0 {
					ready = append(ready, child)
				}
			}
		}
	}
	if done != len(tasks) {
		return Plan{}, ErrCycle
	}
	return result, nil
}
