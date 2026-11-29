package main

import (
	"bytes"
	"encoding/json"
	core "github.com/mmxb88/Aeverix/reconstruction/core"
	"strings"
	"testing"
)

func TestStrictEnvelope(t *testing.T) {
	s := &session{}
	for _, tc := range []struct {
		raw  string
		code int
	}{
		{`{"jsonrpc":"2.0","id":1,"id":2,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","m\u0065thod":"ping"}`, -32600},
		{`{"JSONRPC":"2.0","id":1,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","extra":1}`, -32600},
		{`{"jsonrpc":"2.0","id":null,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":1.5,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":1e0,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":9223372036854775808,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":true,"method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":"\ud800","method":"ping"}`, -32700},
		{`{"jsonrpc":"2.0","id":"\udc00","method":"ping"}`, -32700},
		{`{"jsonrpc":"2.0","id":"\ud800\u0041","method":"ping"}`, -32700},
		{"{\"jsonrpc\":\"2.0\",\"id\":\"\xff\",\"method\":\"ping\"}", -32700},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","params":null}`, -32602},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":[]}}`, -32602},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":{"a":1,"\u0061":2}}}`, -32600},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":{"a":` + strings.Repeat("[", 32) + "0" + strings.Repeat("]", 32) + `}}}`, -32600},
		{`{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":{"a":[` + strings.Repeat("0,", maxJSONTokens) + `0]}}}`, -32600},
		{`{"jsonrpc":"2.0","id":"` + strings.Repeat("a", maxIDBytes+1) + `","method":"ping"}`, -32600},
		{`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"ProtocolVersion":"2025-11-25"}}`, -32602},
		{`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":null}}`, -32602},
	} {
		r := s.handle([]byte(tc.raw))
		if r == nil || r.Error == nil || r.Error.Code != tc.code {
			t.Fatalf("%q: %+v", tc.raw[:min(100, len(tc.raw))], r)
		}
	}
	for _, id := range []string{`9223372036854775807`, `-9223372036854775808`, `"\ud83d\ude00"`, `"\\ud800"`, `"\ufffd"`} {
		r := s.handle([]byte(`{"jsonrpc":"2.0","id":` + id + `,"method":"ping"}`))
		if r == nil || r.Error != nil || string(r.ID) != id {
			t.Fatalf("id %s: %+v", id, r)
		}
	}
	if s.initialized || s.ready {
		t.Fatal("invalid request changed state")
	}
}
func TestStrictLifecycle(t *testing.T) {
	s := &session{}
	call := func(x string) *response { return s.handle([]byte(x)) }
	if r := call(`{"jsonrpc":"2.0","method":"initialize","params":{"protocolVersion":"2025-11-25"}}`); r != nil || s.initialized {
		t.Fatal("notification initialized")
	}
	if r := call(`{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"client","version":"1"}}}`); r.Error != nil {
		t.Fatal(r)
	}
	if r := call(`{"jsonrpc":"2.0","method":"notifications/initialized","params":{"bad":1}}`); r != nil || s.ready {
		t.Fatal("invalid notification")
	}
	if r := call(`{"jsonrpc":"2.0","id":2,"method":"tools/list"}`); r.Error.Code != -32002 {
		t.Fatal(r)
	}
	if r := call(`{"jsonrpc":"2.0","method":"notifications/initialized","params":{}}`); r != nil || !s.ready {
		t.Fatal("not ready")
	}
	for _, params := range []string{`{"Name":"aevrix_run","arguments":{"code":"emit 1;"}}`, `{"name":"aevrix_run","arguments":{"code":"emit 1;","code":"let x=1;"}}`, `{"name":"aevrix_batch","arguments":{"jobs":[{"code":"let x=1;","budget":1,"budget":2}]}}`, `{"name":"aevrix_check","arguments":{"code":"let x=1;"},"extra":true}`} {
		r := call(`{"jsonrpc":"2.0","id":3,"method":"tools/call","params":` + params + `}`)
		if r.Error == nil {
			t.Fatal(params)
		}
	}
}
func TestStructuredMCP(t *testing.T) {
	s := &session{policy: core.Permissions{AllowEmit: true}, initialized: true, ready: true}
	call := func(s *session, code, engine string, extra map[string]any) *response {
		a := map[string]any{"code": code, "engine": engine, "format": "structured"}
		for k, v := range extra {
			a[k] = v
		}
		b, _ := json.Marshal(map[string]any{"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": map[string]any{"name": "aevrix_run", "arguments": a, "_meta": map[string]any{"progressToken": "p"}}})
		return s.handle(b)
	}
	for _, engine := range []string{"reference", "bytecode"} {
		for _, tc := range []struct {
			src    string
			status string
			n      int
			extra  map[string]any
		}{
			{`emit 9223372036854775807; emit false; emit "\xff"; emit ints(1,2);`, "ok", 4, nil},
			{`let x=1;`, "ok", 0, nil}, {`emit 42; assert false;`, "error", 0, nil}, {`emit 42;`, "error", 0, map[string]any{"output_bytes": 2}},
		} {
			r := call(s, tc.src, engine, tc.extra)
			if r.Error != nil {
				t.Fatal(r.Error)
			}
			m := r.Result.(map[string]any)
			report := m["structuredContent"].(core.StructuredReport)
			b, _ := json.Marshal(report)
			if string(b) != m["content"].([]any)[0].(map[string]any)["text"] || report.Status != tc.status || m["isError"] != (tc.status == "error") {
				t.Fatal(m)
			}
			if tc.status == "error" {
				if report.Values != nil {
					t.Fatal("partial values")
				}
			} else if report.Values == nil || len(*report.Values) != tc.n {
				t.Fatal(report)
			}
			if tc.n == 4 {
				v := *report.Values
				if *v[0].Int != "9223372036854775807" || *v[1].Bool || *v[2].StringBase64 != "/w==" || len(*v[3].Ints) != 2 {
					t.Fatal(v)
				}
			}
		}
	}
	denied := &session{initialized: true, ready: true}
	r := call(denied, `if false {emit 1;}`, "bytecode", nil)
	if r.Result.(map[string]any)["structuredContent"].(core.StructuredReport).Error != "permission_denied" {
		t.Fatal(r)
	}
	for _, engine := range []string{"isolated-reference", "isolated-bytecode"} {
		if r := call(s, `emit 1;`, engine, nil); r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(r)
		}
	}
	for _, v := range []any{nil, 1, "unknown"} {
		if r := call(s, `emit 1;`, "reference", map[string]any{"format": v}); r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(r)
		}
	}
}
func TestStrictTransportRecovery(t *testing.T) {
	var b bytes.Buffer
	input := "{bad\n" + `{"jsonrpc":"2.0","id":1,"method":"ping","params":{"_meta":{"x":1,"x":2}}}` + "\n" + `{"jsonrpc":"2.0","id":2,"method":"ping"}` + "\n"
	if e := serve(strings.NewReader(input), &b); e != nil {
		t.Fatal(e)
	}
	lines := strings.Split(strings.TrimSpace(b.String()), "\n")
	if len(lines) != 3 || !strings.Contains(lines[2], `"result":{}`) {
		t.Fatal(b.String())
	}
}
