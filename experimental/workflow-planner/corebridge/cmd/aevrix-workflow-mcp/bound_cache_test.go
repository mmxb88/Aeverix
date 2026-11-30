package main

import (
	"encoding/json"
	"reflect"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
)

func TestBoundCacheSession(t *testing.T) {
	p := workflow.Policy{Workers: 2, Fuel: 200, OutputBytes: 100, AllowEmit: true}
	s := &session{policy: p, boundCache: &core.BoundCache{}, initialized: true, ready: true}
	fresh := &session{policy: p, initialized: true, ready: true}
	calls := []string{
		`{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"aevrix_typedflow","arguments":{"tasks":[{"id":"source","code":"emit 6;","fuel":100,"depends_on":[],"output_type":"int","bindings":[]},{"id":"sink","code":"emit input_x * 7;","fuel":100,"depends_on":["source"],"output_type":"int","bindings":[{"name":"input_x","from":"source"}]}]}}}`,
		`{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"aevrix_recordflow","arguments":{"tasks":[{"id":"source","code":"emit 6;","fuel":100,"depends_on":[],"fields":[{"name":"value","type":"int"}],"bindings":[]},{"id":"sink","code":"emit input_x * 7;","fuel":100,"depends_on":["source"],"fields":[{"name":"value","type":"int"}],"bindings":[{"name":"input_x","from":"source","field":"value"}]}]}}}`,
	}
	for i := 0; i < 2; i++ {
		for _, q := range calls {
			got, want := s.handle([]byte(q)), fresh.handle([]byte(q))
			if got == nil || got.Error != nil || !reflect.DeepEqual(got, want) {
				t.Fatal(got, want)
			}
			m, ok := got.Result.(map[string]any)
			if !ok || m["isError"] != false {
				t.Fatal(got)
			}
		}
	}
	if s.boundCache.Stats().Entries != 2 {
		t.Fatal(s.boundCache.Stats())
	}
	s.policy.AllowEmit = false
	for _, q := range calls {
		r := s.handle([]byte(q))
		if r == nil || r.Error != nil || r.Result.(map[string]any)["isError"] != true || r.Result.(map[string]any)["structuredContent"] != nil {
			t.Fatal(r)
		}
	}
	if s.boundCache.Stats().Entries != 2 {
		t.Fatal(s.boundCache.Stats())
	}
	var q map[string]any
	if e := json.Unmarshal([]byte(calls[0]), &q); e != nil {
		t.Fatal(e)
	}
	q["params"].(map[string]any)["arguments"].(map[string]any)["bound_cache"] = true
	raw, e := json.Marshal(q)
	if e != nil {
		t.Fatal(e)
	}
	if r := s.handle(raw); r == nil || r.Error == nil || r.Error.Code != -32602 {
		t.Fatal(r)
	}
}
