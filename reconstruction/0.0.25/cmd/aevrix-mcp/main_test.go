package main

import (
	"bytes"
	"encoding/json"
	"github.com/mmxb88/Aeverix/reconstruction/core"
	"strings"
	"testing"
)

func TestSession(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}}
	call := func(v string) *response { return s.handle([]byte(v)) }
	if r := call(`{"jsonrpc":"2.0","id":1,"method":"tools/list"}`); r.Error == nil {
		t.Fatal("premature tools")
	}
	if r := call(`{"jsonrpc":"2.0","id":2,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}`); r.Error != nil || r.Result.(map[string]any)["protocolVersion"] != "2025-06-18" {
		t.Fatal(r)
	}
	if r := call(`{"jsonrpc":"2.0","method":"notifications/initialized"}`); r != nil {
		t.Fatal("notification response")
	}
	if r := call(`{"jsonrpc":"2.0","id":3,"method":"tools/list"}`); r.Error != nil {
		t.Fatal(r)
	}
	for _, x := range []struct {
		code   string
		budget int
		fail   bool
	}{{`emit "ok";`, 100, false}, {`fn f(n:int)->int { return n+1; } emit f(5);`, 100, false}, {`fn f()->int { return f(); } emit f();`, 10000, true}, {`emit 1/0;`, 100, true}, {`emit 1;`, 1, true}, {`emit readFile("a");`, 100, true}} {
		q, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": map[string]any{"name": "aevrix_run", "arguments": map[string]any{"code": x.code, "budget": x.budget}}})
		r := s.handle(q)
		if r.Error != nil || r.Result.(map[string]any)["isError"] != x.fail {
			t.Fatal(r)
		}
	}
	if r := call(`{"jsonrpc":"2.0","id":5,"method":"unknown"}`); r.Error == nil || r.Error.Code != -32601 {
		t.Fatal(r)
	}
	if r := call(`{bad`); r.Error == nil || r.Error.Code != -32700 {
		t.Fatal(r)
	}
}
func TestTransport(t *testing.T) {
	var b bytes.Buffer
	if e := serve(strings.NewReader(`{"jsonrpc":"2.0","id":1,"method":"ping"}`+"\n"), &b); e != nil || !strings.Contains(b.String(), `"result":{}`) {
		t.Fatal(e, b.String())
	}
	if e := serve(strings.NewReader(strings.Repeat("x", maxMessage+1)), &b); e == nil {
		t.Fatal("oversize accepted")
	}
}

func TestBytecodeTool(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}, initialized: true, ready: true}
	for _, engine := range []string{"reference", "bytecode"} {
		q, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": map[string]any{"name": "aevrix_run", "arguments": map[string]any{"code": "emit 6*7;", "engine": engine}}})
		r := s.handle(q)
		if r.Error != nil || r.Result.(map[string]any)["isError"] != false || r.Result.(map[string]any)["content"].([]any)[0].(map[string]any)["text"] != "42\n" {
			t.Fatal(r)
		}
	}
	r := s.handle([]byte(`{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"aevrix_run","arguments":{"code":"emit 1;","engine":"unknown"}}}`))
	if r.Error == nil || r.Error.Code != -32602 {
		t.Fatal(r)
	}
}

func TestSessionCacheIsolation(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}, initialized: true, ready: true}
	run := func(s *session, budget int) bool {
		q, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": map[string]any{"name": "aevrix_run", "arguments": map[string]any{"code": "emit 6*7;", "engine": "bytecode", "budget": budget}}})
		r := s.handle(q)
		if r.Error != nil {
			t.Fatal(r.Error)
		}
		return r.Result.(map[string]any)["isError"].(bool)
	}
	if run(s, 100) || !run(s, 1) || run(s, 100) || s.cache.Stats().Entries != 1 {
		t.Fatal("cache/budget mismatch")
	}
	other := &session{policy: core.Permissions{AllowEmit: true}, initialized: true, ready: true}
	if other.cache.Stats().Entries != 0 {
		t.Fatal("cache shared")
	}
	if run(other, 100) || other.cache.Stats().Entries != 1 {
		t.Fatal("other session")
	}
}

func TestSchemaRejection(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}, initialized: true, ready: true}
	for _, args := range []string{`null`, `[]`, `{}`, `{"code":null}`, `{"code":1}`, `{"code":"emit 1;","budget":null}`, `{"code":"emit 1;","budget":0}`, `{"code":"emit 1;","budget":10001}`, `{"code":"emit 1;","budget":1.5}`, `{"code":"emit 1;","engine":null}`, `{"code":"emit 1;","engine":""}`, `{"code":"emit 1;","extra":true}`, `{"Code":"emit 1;"}`} {
		t.Run(args, func(t *testing.T) {
			r := s.handle([]byte(`{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"aevrix_run","arguments":` + args + `}}`))
			if r == nil || r.Error == nil || r.Error.Code != -32602 {
				t.Fatal(r)
			}
		})
	}
	for _, msg := range []string{`[]`, `1`, `true`, `"hello"`, `null`} {
		r := s.handle([]byte(msg))
		if r == nil || r.Error == nil || r.Error.Code != -32600 {
			t.Fatal(msg, r)
		}
	}
}
