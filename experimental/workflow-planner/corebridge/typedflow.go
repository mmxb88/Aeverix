package corebridge

import (
	"context"
	"strings"
	"sync"
	"unicode/utf8"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// TypedExecution uses the core's tagged union (int64 decimal strings, bool,
// UTF-8 string, and lists of decimal int64 strings). No source rewriting.
type TypedExecution struct {
	workflow.Execution
	Values map[string]core.Value
}

type typedBackend struct {
	cache    *core.BoundCache
	prepared map[string]*core.BoundProgram
	programs map[string]DataProgram
	values   map[string]core.Value
}

func typedType(typ string) bool {
	return typ == "int" || typ == "bool" || typ == "string" || typ == "ints"
}

func (b *typedBackend) Check(p workflow.Program, policy workflow.Policy) error {
	types := make(map[string]string, len(b.programs[p.ID].Bindings))
	for _, binding := range b.programs[p.ID].Bindings {
		types[binding.Name] = b.programs[binding.From].OutputType
	}
	prepared, err := prepareWorkflowBound(b.cache, p.Code, types, core.Permissions{AllowEmit: policy.AllowEmit})
	if err != nil {
		return err
	}
	b.prepared[p.ID] = prepared
	return nil
}

// Match the VM's textual output accounting. Values originate only from the
// trusted collector. Binary strings are explicitly refused by this workflow.
func typedText(v core.Value) (string, bool) {
	switch v.Type {
	case "int":
		if v.Int != nil {
			return *v.Int + "\n", true
		}
	case "bool":
		if v.Bool != nil {
			if *v.Bool {
				return "true\n", true
			}
			return "false\n", true
		}
	case "string":
		if v.String != nil && utf8.ValidString(*v.String) {
			return *v.String + "\n", true
		}
	case "ints":
		if v.Ints != nil {
			return "[" + strings.Join(*v.Ints, ", ") + "]\n", true
		}
	}
	return "", false
}

func (b *typedBackend) RunWave(ctx context.Context, ps []workflow.Program, policy workflow.Policy) ([]workflow.Outcome, error) {
	if len(ps) == 0 || len(ps) > policy.Workers || len(ps) > workflow.MaxWorkers {
		return nil, workflow.ErrInvalid
	}
	inputs := make([]map[string]core.Value, len(ps))
	for i, p := range ps {
		inputs[i] = map[string]core.Value{}
		for _, binding := range b.programs[p.ID].Bindings {
			v, ok := b.values[binding.From]
			if !ok {
				return nil, workflow.ErrExecution
			}
			inputs[i][binding.Name] = v
		}
	}
	out := make([]workflow.Outcome, len(ps))
	values := make([]core.Value, len(ps))
	var wg sync.WaitGroup
	for i, p := range ps {
		wg.Add(1)
		go func(i int, p workflow.Program) {
			defer wg.Done()
			limits := core.DefaultLimits(p.Fuel)
			limits.OutputBytes = policy.OutputBytes
			r, err := b.prepared[p.ID].RunContext(ctx, inputs[i], limits)
			if err != nil || r.Values == nil || len(*r.Values) != 1 {
				out[i].Err = workflow.ErrExecution
				return
			}
			v := (*r.Values)[0]
			text, ok := typedText(v)
			if !ok || v.Type != b.programs[p.ID].OutputType {
				out[i].Err = workflow.ErrExecution
				return
			}
			values[i] = v
			out[i] = workflow.Outcome{Output: text, Steps: r.Steps}
		}(i, p)
	}
	wg.Wait()
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	for _, o := range out {
		if o.Err != nil {
			return nil, workflow.ErrExecution
		}
	}
	for i, p := range ps {
		b.values[p.ID] = values[i]
	}
	return out, nil
}

// ExecuteTyped binds values from direct dependencies in native VM memory.
// The host's source/fuel/output policy and per-task native input/list limits
// are enforced independently. Each task emits exactly one declared value.
// No partial data escapes on failure. Legacy ExecuteData remains unchanged.
func ExecuteTyped(ctx context.Context, tasks []DataProgram, policy workflow.Policy) (TypedExecution, error) {
	if len(tasks) == 0 || len(tasks) > workflow.MaxTasks || !policy.AllowEmit {
		return TypedExecution{}, workflow.ErrInvalid
	}
	b := &typedBackend{cache: boundWorkflowCache(ctx), prepared: map[string]*core.BoundProgram{}, programs: map[string]DataProgram{}, values: map[string]core.Value{}}
	ps := make([]workflow.Program, len(tasks))
	for i, t := range tasks {
		if !typedType(t.OutputType) || len(t.Bindings) > core.MaxBoundInputs || len(t.DependsOn) > workflow.MaxDependencies {
			return TypedExecution{}, workflow.ErrInvalid
		}
		if _, ok := b.programs[t.ID]; ok {
			return TypedExecution{}, workflow.ErrInvalid
		}
		t.Bindings = append([]Binding(nil), t.Bindings...)
		t.DependsOn = append([]string(nil), t.DependsOn...)
		b.programs[t.ID] = t
		ps[i] = t.Program
	}
	for _, t := range b.programs {
		deps, names := map[string]bool{}, map[string]bool{}
		for _, d := range t.DependsOn {
			deps[d] = true
		}
		for _, binding := range t.Bindings {
			if !bindingName(binding.Name) || names[binding.Name] || !deps[binding.From] {
				return TypedExecution{}, workflow.ErrInvalid
			}
			if _, ok := b.programs[binding.From]; !ok {
				return TypedExecution{}, workflow.ErrInvalid
			}
			names[binding.Name] = true
		}
	}
	x, err := workflow.Execute(ctx, ps, policy, b)
	if err != nil {
		return TypedExecution{}, err
	}
	if len(b.values) != len(tasks) {
		return TypedExecution{}, workflow.ErrExecution
	}
	return TypedExecution{Execution: x, Values: b.values}, nil
}
