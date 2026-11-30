package corebridge

import (
	"context"
	"strings"
	"sync"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// RecordProgram declares a flat named output schema in emit order. Fields
// bind directly to native VM inputs, never to generated source.
const MaxRecordFields = 16

type Field struct{ Name, Type string }
type FieldBinding struct{ Name, From, Field string }
type RecordProgram struct {
	workflow.Program
	Fields   []Field
	Bindings []FieldBinding
}
type RecordExecution struct {
	workflow.Execution
	Records map[string]map[string]core.Value
}

type recordBackend struct {
	cache    *core.BoundCache
	prepared map[string]*core.BoundProgram
	programs map[string]RecordProgram
	schemas  map[string]map[string]string
	records  map[string]map[string]core.Value
}

func fieldName(s string) bool {
	if len(s) == 0 || len(s) > 64 {
		return false
	}
	for i, c := range s {
		if !(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || i > 0 && (c >= '0' && c <= '9' || c == '_')) {
			return false
		}
	}
	return true
}

func (b *recordBackend) Check(p workflow.Program, policy workflow.Policy) error {
	types := make(map[string]string, len(b.programs[p.ID].Bindings))
	for _, binding := range b.programs[p.ID].Bindings {
		types[binding.Name] = b.schemas[binding.From][binding.Field]
	}
	prepared, err := prepareWorkflowBound(b.cache, p.Code, types, core.Permissions{AllowEmit: policy.AllowEmit})
	if err != nil {
		return err
	}
	b.prepared[p.ID] = prepared
	return nil
}

func (b *recordBackend) RunWave(ctx context.Context, ps []workflow.Program, policy workflow.Policy) ([]workflow.Outcome, error) {
	if len(ps) == 0 || len(ps) > policy.Workers || len(ps) > workflow.MaxWorkers {
		return nil, workflow.ErrInvalid
	}
	inputs := make([]map[string]core.Value, len(ps))
	for i, p := range ps {
		inputs[i] = map[string]core.Value{}
		for _, binding := range b.programs[p.ID].Bindings {
			v, ok := b.records[binding.From][binding.Field]
			if !ok {
				return nil, workflow.ErrExecution
			}
			inputs[i][binding.Name] = v
		}
	}
	out := make([]workflow.Outcome, len(ps))
	records := make([]map[string]core.Value, len(ps))
	var wg sync.WaitGroup
	for i, p := range ps {
		wg.Add(1)
		go func(i int, p workflow.Program) {
			defer wg.Done()
			limits := core.DefaultLimits(p.Fuel)
			limits.OutputBytes = policy.OutputBytes
			r, err := b.prepared[p.ID].RunContext(ctx, inputs[i], limits)
			fields := b.programs[p.ID].Fields
			if err != nil || r.Values == nil || len(*r.Values) != len(fields) {
				out[i].Err = workflow.ErrExecution
				return
			}
			var text strings.Builder
			record := make(map[string]core.Value, len(fields))
			for k, f := range fields {
				v := (*r.Values)[k]
				s, ok := typedText(v)
				if !ok || v.Type != f.Type || len(s) > policy.OutputBytes-text.Len() {
					out[i].Err = workflow.ErrExecution
					return
				}
				text.WriteString(s)
				record[f.Name] = v
			}
			records[i] = record
			out[i] = workflow.Outcome{Output: text.String(), Steps: r.Steps}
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
		b.records[p.ID] = records[i]
	}
	return out, nil
}

// ExecuteRecords verifies names, types and direct field references before
// execution. The number and types of emitted values are checked at runtime.
// The existing workflow and native input budgets apply; field metadata is
// separately bounded. No partial records escape. Records are a host-level
// schema, not a new language value, and cannot contain nested records.
func ExecuteRecords(ctx context.Context, tasks []RecordProgram, policy workflow.Policy) (RecordExecution, error) {
	if len(tasks) == 0 || len(tasks) > workflow.MaxTasks || !policy.AllowEmit {
		return RecordExecution{}, workflow.ErrInvalid
	}
	b := &recordBackend{cache: boundWorkflowCache(ctx), prepared: map[string]*core.BoundProgram{}, programs: map[string]RecordProgram{}, schemas: map[string]map[string]string{}, records: map[string]map[string]core.Value{}}
	ps := make([]workflow.Program, len(tasks))
	for i, t := range tasks {
		if len(t.Fields) == 0 || len(t.Fields) > MaxRecordFields || len(t.Bindings) > core.MaxBoundInputs || len(t.DependsOn) > workflow.MaxDependencies {
			return RecordExecution{}, workflow.ErrInvalid
		}
		if _, ok := b.programs[t.ID]; ok {
			return RecordExecution{}, workflow.ErrInvalid
		}
		t.Fields = append([]Field(nil), t.Fields...)
		t.Bindings = append([]FieldBinding(nil), t.Bindings...)
		t.DependsOn = append([]string(nil), t.DependsOn...)
		schema := make(map[string]string, len(t.Fields))
		for _, f := range t.Fields {
			if !fieldName(f.Name) || !typedType(f.Type) || schema[f.Name] != "" {
				return RecordExecution{}, workflow.ErrInvalid
			}
			schema[f.Name] = f.Type
		}
		b.programs[t.ID], b.schemas[t.ID], ps[i] = t, schema, t.Program
	}
	for _, t := range b.programs {
		deps, names := map[string]bool{}, map[string]bool{}
		for _, d := range t.DependsOn {
			deps[d] = true
		}
		for _, v := range t.Bindings {
			if !bindingName(v.Name) || names[v.Name] || !deps[v.From] || b.schemas[v.From][v.Field] == "" {
				return RecordExecution{}, workflow.ErrInvalid
			}
			names[v.Name] = true
		}
	}
	x, err := workflow.Execute(ctx, ps, policy, b)
	if err != nil {
		return RecordExecution{}, err
	}
	if len(b.records) != len(tasks) {
		return RecordExecution{}, workflow.ErrExecution
	}
	return RecordExecution{Execution: x, Records: b.records}, nil
}
