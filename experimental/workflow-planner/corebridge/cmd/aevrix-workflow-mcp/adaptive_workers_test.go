package main

import (
	"encoding/json"
	"reflect"
	"strings"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func TestAdaptiveHostPolicy(t *testing.T) {
	p := workflow.Policy{Workers: 3, Fuel: 500, OutputBytes: 128, AllowEmit: true}
	s := &session{policy: p}
	if got := s.policyForCall(); got != p {
		t.Fatal(got)
	}
	for _, tc := range []struct {
		sample core.ResourceSample
		want   int
	}{
		{core.ResourceSample{}, 1},
		{core.ResourceSample{CPUs: 4, MemoryKnown: true, Headroom: 32 << 20}, 1},
		{core.ResourceSample{CPUs: 4, MemoryKnown: true, Headroom: 96 << 20}, 2},
		{core.ResourceSample{CPUs: 1, MemoryKnown: true, Headroom: 1 << 30}, 1},
		{core.ResourceSample{CPUs: 4, MemoryKnown: true, Headroom: 1 << 30}, 3},
	} {
		s.resourceSample = func() core.ResourceSample { return tc.sample }
		want := p
		want.Workers = tc.want
		if got := s.policyForCall(); got != want || s.policy != p {
			t.Fatal(tc, got, s.policy)
		}
	}
	s.policy.Workers = 1
	s.resourceSample = func() core.ResourceSample { t.Fatal("unnecessary sample"); return core.ResourceSample{} }
	if got := s.policyForCall(); got.Workers != 1 {
		t.Fatal(got)
	}
}

func independentCall(t *testing.T, tool string) string {
	t.Helper()
	var tasks []map[string]any
	for _, id := range []string{"c", "b", "a"} {
		v := map[string]any{"id": id, "code": "emit 42;", "fuel": 100, "depends_on": []string{}}
		switch tool {
		case dataTool, typedTool:
			v["output_type"] = "int"
			v["bindings"] = []any{}
		case recordTool:
			v["fields"] = []any{map[string]string{"name": "amount", "type": "int"}}
			v["bindings"] = []any{}
		}
		tasks = append(tasks, v)
	}
	a, err := json.Marshal(map[string]any{"tasks": tasks})
	if err != nil {
		t.Fatal(err)
	}
	return strings.Replace(call(string(a)), toolName, tool, 1)
}

func TestAdaptiveAllToolsResample(t *testing.T) {
	p := granted()
	p.Workers = 4
	p.OutputBytes = 1024
	for _, tool := range []string{toolName, dataTool, typedTool, recordTool} {
		t.Run(tool, func(t *testing.T) {
			s := ready(t, p)
			calls := 0
			s.resourceSample = func() core.ResourceSample {
				calls++
				if calls == 1 {
					return core.ResourceSample{}
				}
				return core.ResourceSample{CPUs: 4, Headroom: 1 << 30, MemoryKnown: true}
			}
			q := independentCall(t, tool)
			for _, want := range [][][]string{{{"a"}, {"b"}, {"c"}}, {{"a", "b", "c"}}} {
				m := result(t, s.handle([]byte(q)), false)
				v := m["structuredContent"].(map[string]any)
				if !reflect.DeepEqual(v["waves"], want) || v["declared_fuel"] != 300 {
					t.Fatal(v, want)
				}
			}
			if calls != 2 || s.policy != p {
				t.Fatal(calls, s.policy)
			}
		})
	}
}

func TestAdaptivePermissionsAndAgentOverride(t *testing.T) {
	p := granted()
	p.AllowEmit = false
	s := ready(t, p)
	calls := 0
	s.resourceSample = func() core.ResourceSample { calls++; return core.ResourceSample{} }
	for _, tool := range []string{toolName, dataTool, typedTool, recordTool} {
		q := independentCall(t, tool)
		m := result(t, s.handle([]byte(q)), true)
		if m["structuredContent"] != nil {
			t.Fatal(m)
		}
		q = strings.Replace(q, `"tasks":`, `"adaptive_workers":false,"tasks":`, 1)
		r := s.handle([]byte(q))
		if r == nil || r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(r)
		}
	}
	if calls != 4 {
		t.Fatal(calls)
	}
}


// Full MCP transport integration test: not executed in the partial local checkout.
func TestAdaptiveDispatchAllTools(t *testing.T) {
	p := granted()
	p.Workers = 4
	p.OutputBytes = 1024
	for _, tool := range []string{toolName, dataTool, typedTool, recordTool} {
		t.Run(tool, func(t *testing.T) {
			q := independentCall(t, tool)
			fixed := ready(t, p)
			want := result(t, fixed.handle([]byte(q)), false)["structuredContent"]
			s := ready(t, p)
			s.adaptiveDispatch = true
			calls := 0
			s.resourceSample = func() core.ResourceSample {
				calls++
				if calls == 2 {
					return core.ResourceSample{}
				}
				return core.ResourceSample{CPUs: 4, Headroom: 1 << 30, MemoryKnown: true}
			}
			got := result(t, s.handle([]byte(q)), false)["structuredContent"]
			if calls != 3 || !reflect.DeepEqual(got, want) || s.policy != p {
				t.Fatal(calls, got, want, s.policy)
			}
		})
	}
}
