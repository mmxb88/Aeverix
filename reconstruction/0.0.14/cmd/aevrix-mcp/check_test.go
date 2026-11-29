package main

import (
	"encoding/json"
	"testing"
)

func TestStaticCheckTool(t *testing.T) {
	s := &session{ready: true}
	call := func(args string) *response {
		return s.handle([]byte(`{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"aevrix_check","arguments":` + args + `}}`))
	}
	for _, a := range []string{`null`, `{}`, `{"code":null}`, `{"code":1}`, `{"code":"emit 1;","budget":1}`, `{"Code":"emit 1;"}`} {
		r := call(a)
		if r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(a, r)
		}
	}
	r := call(`{"code":"assert false; emit 1/0;"}`)
	if r.Error != nil || r.Result.(map[string]any)["isError"] != false {
		t.Fatal(r)
	}
	var data map[string]any
	if e := json.Unmarshal([]byte(r.Result.(map[string]any)["content"].([]any)[0].(map[string]any)["text"].(string)), &data); e != nil || data["required_permissions"].([]any)[0] != "emit" {
		t.Fatal(data, e)
	}
	r = call(`{"code":"if false {emit missing;}"}`)
	if r.Error != nil || r.Result.(map[string]any)["isError"] != true {
		t.Fatal(r)
	}
	if s.cache.Stats().Entries != 0 || s.scheduler != nil {
		t.Fatal("check touched runtime")
	}
}
