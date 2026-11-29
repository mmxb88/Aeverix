package main

import (
	"encoding/json"
	"github.com/mmxb88/Aeverix/reconstruction/core"
	"testing"
)

func TestHostPolicy(t *testing.T) {
	call := func(s *session, name string, args any) *response {
		b, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": map[string]any{"name": name, "arguments": args}})
		return s.handle(b)
	}
	denied := &session{ready: true}
	defer denied.close()
	allowed := &session{ready: true, policy: core.Permissions{AllowEmit: true}}
	defer allowed.close()
	for _, engine := range []string{"reference", "bytecode", "isolated-reference", "isolated-bytecode"} {
		r := call(denied, "aevrix_run", map[string]any{"code": "if false {emit 1;}", "engine": engine})
		if r.Error != nil || r.Result.(map[string]any)["isError"] != true || r.Result.(map[string]any)["content"].([]any)[0].(map[string]any)["text"] != core.ErrPermission.Error() {
			t.Fatal(engine, r)
		}
	}
	if r := call(denied, "aevrix_run", map[string]any{"code": "emit 1;", "allow_emit": true}); r.Error == nil {
		t.Fatal("agent granted its own permission")
	}
	if r := call(denied, "aevrix_batch", map[string]any{"jobs": []any{map[string]any{"code": "let x=1;"}, map[string]any{"code": "emit 1;"}}}); r.Error != nil || r.Result.(map[string]any)["isError"] != true || denied.scheduler != nil {
		t.Fatal("batch admitted", r)
	}
	if r := call(denied, "aevrix_check", map[string]any{"code": "emit 1;"}); r.Error != nil || r.Result.(map[string]any)["isError"] != false {
		t.Fatal(r)
	}
	for _, s := range []*session{allowed, denied, allowed, denied} {
		r := call(s, "aevrix_run", map[string]any{"code": "emit 42;", "engine": "bytecode"})
		if r.Error != nil || r.Result.(map[string]any)["isError"] == s.policy.AllowEmit {
			t.Fatal(r)
		}
	}
	if denied.cache.Stats().Entries != 0 {
		t.Fatal("denied source cached")
	}
}
