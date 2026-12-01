package workflow

import (
	"context"
	"errors"
	"fmt"
)

const MaxProgramBytes = 65536
const MaxWorkflowBytes = 256 << 10
const CoreMaxFuel = 10000

type Program struct {
	Task
	Code string
}

// Policy must come from the trusted host, never from agent input.
type Policy struct {
	Workers, Fuel, OutputBytes int
	AllowEmit                  bool
}

type Outcome struct {
	Output string
	Steps  int
	Err    error
}

// Backend is trusted host code. Check must not execute a program. RunWave
// must enforce each program's fuel and the host output/permission policy,
// return outcomes in input order, and finish all admitted work before returning.
type Backend interface {
	Check(Program, Policy) error
	RunWave(context.Context, []Program, Policy) ([]Outcome, error)
}

type Execution struct {
	Plan    Plan
	Results map[string]Outcome
}

var ErrPreflight = errors.New("workflow preflight failed")
var ErrExecution = errors.New("workflow execution failed")

// Execute preflights the entire graph before dispatching any wave. Failure or
// cancellation stops later waves (including independent work) and withholds
// all results. Already started work is not rolled back. Dependencies are order
// constraints, not data bindings. No result is passed as executable source.
func Execute(ctx context.Context, programs []Program, policy Policy, backend Backend) (Execution, error) {
	if ctx == nil || backend == nil || policy.Fuel < 1 || policy.Fuel > MaxTasks*CoreMaxFuel || policy.OutputBytes < 0 || policy.OutputBytes > MaxProgramBytes || len(programs) == 0 || len(programs) > MaxTasks {
		return Execution{}, ErrInvalid
	}
	if err := ctx.Err(); err != nil {
		return Execution{}, err
	}
	tasks := make([]Task, 0, len(programs))
	byID := make(map[string]Program, len(programs))
	size := 0
	for _, p := range programs {
		if p.Fuel < 1 || p.Fuel > CoreMaxFuel || len(p.Code) == 0 || len(p.Code) > MaxProgramBytes || len(p.DependsOn) > MaxDependencies {
			return Execution{}, ErrInvalid
		}
		size += len(p.Code)
		if size > MaxWorkflowBytes {
			return Execution{}, ErrInvalid
		}
		p.DependsOn = append([]string(nil), p.DependsOn...)
		tasks = append(tasks, p.Task)
		byID[p.ID] = p
	}
	plan, err := Build(tasks, policy.Workers, policy.Fuel)
	if err != nil {
		return Execution{}, err
	}
	for _, wave := range plan.Waves {
		for _, id := range wave {
			if err := ctx.Err(); err != nil {
				return Execution{}, err
			}
			if err := backend.Check(byID[id], policy); err != nil {
				return Execution{}, fmt.Errorf("%w: %s", ErrPreflight, id)
			}
		}
	}
	results := make(map[string]Outcome, len(tasks))
	remainingOutput := policy.OutputBytes
	workerLimit, _ := ctx.Value(workerLimitKey{}).(func() int)
	for _, wave := range plan.Waves {
		if err := ctx.Err(); err != nil {
			return Execution{}, err
		}
		batch := make([]Program, len(wave))
		for i, id := range wave {
			batch[i] = byID[id]
		}
		// The shared output allowance is divided equally, preventing a parallel
		// wave from exceeding the remaining aggregate cap even before validation.
		wavePolicy := policy
		wavePolicy.OutputBytes = remainingOutput / len(batch)
		for offset := 0; offset < len(batch); {
			if err := ctx.Err(); err != nil {
				return Execution{}, err
			}
			width := len(batch) - offset
			if workerLimit != nil && width > 1 {
				width = min(width, max(1, workerLimit()))
			}
			if err := ctx.Err(); err != nil {
				return Execution{}, err
			}
			part := batch[offset : offset+width]
			partPolicy := wavePolicy
			if workerLimit != nil {
				partPolicy.Workers = width
			}
			out, err := backend.RunWave(ctx, part, partPolicy)
			if ctx.Err() != nil {
				return Execution{}, ctx.Err()
			}
			if err != nil || len(out) != len(part) {
				return Execution{}, ErrExecution
			}
			for i, o := range out {
				if o.Err != nil || o.Steps < 0 || o.Steps > part[i].Fuel || len(o.Output) > wavePolicy.OutputBytes || (!policy.AllowEmit && o.Output != "") {
					return Execution{}, fmt.Errorf("%w: %s", ErrExecution, wave[offset+i])
				}
				remainingOutput -= len(o.Output)
				results[wave[offset+i]] = o
			}
			offset += width
		}
	}
	return Execution{Plan: plan, Results: results}, nil
}
