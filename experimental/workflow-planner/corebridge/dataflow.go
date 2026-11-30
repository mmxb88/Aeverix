package corebridge

import (
	"context"
	"errors"
	"strconv"
	"strings"
	"sync"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

// Binding imports exactly one typed scalar from a direct dependency.
// Name must be an ASCII identifier beginning with input_.
type Binding struct{ Name, From string }
type DataProgram struct {
	workflow.Program
	OutputType string
	Bindings   []Binding
}

type Scalar struct {
	Type  string `json:"type"`
	Value string `json:"value"`
}
type DataExecution struct {
	workflow.Execution
	Values map[string]Scalar
}

func bindingName(s string) bool {
	if !strings.HasPrefix(s, "input_") || len(s) <= 6 || len(s) > 64 {
		return false
	}
	for _, c := range s[6:] {
		if !(c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c >= '0' && c <= '9' || c == '_') {
			return false
		}
	}
	return true
}
func scalarLiteral(v Scalar) (string, bool) {
	switch v.Type {
	case "int":
		n, err := strconv.ParseInt(v.Value, 10, 64)
		if err != nil || strconv.FormatInt(n, 10) != v.Value {
			return "", false
		}
		if n == -1<<63 {
			return "(-9223372036854775807 - 1)", true
		}
		return strconv.FormatInt(n, 10), true
	case "bool":
		if v.Value == "true" || v.Value == "false" {
			return v.Value, true
		}
	}
	return "", false
}
func fromCore(v core.Value) (Scalar, bool) {
	x := Scalar{Type: v.Type}
	switch v.Type {
	case "int":
		if v.Int == nil {
			return Scalar{}, false
		}
		x.Value = *v.Int
	case "bool":
		if v.Bool == nil {
			return Scalar{}, false
		}
		x.Value = strconv.FormatBool(*v.Bool)
	default:
		return Scalar{}, false
	}
	_, ok := scalarLiteral(x)
	return x, ok
}

type dataBackend struct {
	programs map[string]DataProgram
	values   map[string]Scalar
}

func (b *dataBackend) source(p workflow.Program, placeholder bool) (string, error) {
	var src strings.Builder
	for _, binding := range b.programs[p.ID].Bindings {
		v := b.values[binding.From]
		if placeholder {
			v = Scalar{Type: b.programs[binding.From].OutputType, Value: "0"}
			if v.Type == "bool" {
				v.Value = "false"
			}
		}
		literal, ok := scalarLiteral(v)
		if !ok {
			return "", workflow.ErrExecution
		}
		src.WriteString("let " + binding.Name + " = " + literal + ";\n")
	}
	src.WriteString(p.Code)
	if src.Len() > workflow.MaxProgramBytes {
		return "", workflow.ErrInvalid
	}
	return src.String(), nil
}
func (b *dataBackend) Check(p workflow.Program, policy workflow.Policy) error {
	src, err := b.source(p, true)
	if err != nil {
		return err
	}
	p.Code = src
	return (Backend{}).Check(p, policy)
}
func (b *dataBackend) RunWave(ctx context.Context, ps []workflow.Program, policy workflow.Policy) ([]workflow.Outcome, error) {
	if len(ps) == 0 || len(ps) > policy.Workers || len(ps) > workflow.MaxWorkers {
		return nil, workflow.ErrInvalid
	}
	sources := make([]string, len(ps))
	for i, p := range ps {
		src, err := b.source(p, false)
		if err != nil {
			return nil, err
		}
		sources[i] = src
	}
	out := make([]workflow.Outcome, len(ps))
	values := make([]Scalar, len(ps))
	var wg sync.WaitGroup
	for i, p := range ps {
		wg.Add(1)
		go func(i int, p workflow.Program) {
			defer wg.Done()
			limits := core.DefaultLimits(p.Fuel)
			limits.OutputBytes = policy.OutputBytes
			if _, err := core.Check(sources[i]); err != nil {
				out[i].Err = err
				return
			}
			r, err := core.RunStructuredContext(ctx, sources[i], limits, core.Permissions{AllowEmit: policy.AllowEmit}, "bytecode")
			if err != nil || r.Values == nil || len(*r.Values) != 1 {
				out[i].Err = workflow.ErrExecution
				return
			}
			v, ok := fromCore((*r.Values)[0])
			if !ok || v.Type != b.programs[p.ID].OutputType {
				out[i].Err = workflow.ErrExecution
				return
			}
			values[i] = v
			out[i] = workflow.Outcome{Output: v.Value + "\n", Steps: r.Steps}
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

// ExecuteData validates direct bindings and reserves worst-case generated source
// bytes before dispatch. Scalar literals are constructed from validated typed
// values, never from raw emitted text. Generated let instructions consume fuel.
// Every task must emit exactly one int or bool. No partial results escape.
func ExecuteData(ctx context.Context, tasks []DataProgram, policy workflow.Policy) (DataExecution, error) {
	if len(tasks) == 0 || len(tasks) > workflow.MaxTasks || !policy.AllowEmit {
		return DataExecution{}, workflow.ErrInvalid
	}
	b := &dataBackend{programs: make(map[string]DataProgram), values: make(map[string]Scalar)}
	ps := make([]workflow.Program, len(tasks))
	size := 0
	for i, t := range tasks {
		if t.OutputType != "int" && t.OutputType != "bool" || len(t.Bindings) > workflow.MaxDependencies || len(t.DependsOn) > workflow.MaxDependencies {
			return DataExecution{}, workflow.ErrInvalid
		}
		if _, ok := b.programs[t.ID]; ok {
			return DataExecution{}, workflow.ErrInvalid
		}
		t.Bindings = append([]Binding(nil), t.Bindings...)
		t.DependsOn = append([]string(nil), t.DependsOn...)
		if len(t.Code) > workflow.MaxProgramBytes {
			return DataExecution{}, workflow.ErrInvalid
		}
		// 128 bytes per binding conservatively covers name and every int64 literal.
		n := len(t.Code) + 128*len(t.Bindings)
		size += n
		if n > workflow.MaxProgramBytes || size > workflow.MaxWorkflowBytes {
			return DataExecution{}, workflow.ErrInvalid
		}
		b.programs[t.ID] = t
		ps[i] = t.Program
	}
	for _, t := range b.programs {
		deps := map[string]bool{}
		names := map[string]bool{}
		for _, d := range t.DependsOn {
			deps[d] = true
		}
		for _, v := range t.Bindings {
			if !bindingName(v.Name) || names[v.Name] || !deps[v.From] {
				return DataExecution{}, workflow.ErrInvalid
			}
			if _, ok := b.programs[v.From]; !ok {
				return DataExecution{}, workflow.ErrInvalid
			}
			names[v.Name] = true
		}
	}
	x, err := workflow.Execute(ctx, ps, policy, b)
	if err != nil {
		return DataExecution{}, err
	}
	if len(b.values) != len(tasks) {
		return DataExecution{}, errors.New("missing typed results")
	}
	return DataExecution{Execution: x, Values: b.values}, nil
}
