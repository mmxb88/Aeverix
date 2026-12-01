package main

import (
	"bytes"
	"encoding/json"
	"strings"
	"testing"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
)

const initReq = `{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}`
const readyReq = `{"jsonrpc":"2.0","method":"notifications/initialized"}`
const listReq = `{"jsonrpc":"2.0","id":2,"method":"tools/list"}`
const taskJSON = `{"id":"a","code":"emit 6 * 7;","fuel":100,"depends_on":[]}`

func call(args string) string {
	return `{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"aevrix_workflow","arguments":` + args + `}}`
}
func ready(t *testing.T, p workflow.Policy) *session {
	t.Helper()
	s := &session{policy: p}
	if r := s.handle([]byte(initReq)); r == nil || r.Error != nil {
		t.Fatal(r)
	}
	if r := s.handle([]byte(readyReq)); r != nil || !s.ready {
		t.Fatal(r)
	}
	return s
}
func granted() workflow.Policy {
	return workflow.Policy{Workers: 2, Fuel: 500, OutputBytes: 128, AllowEmit: true}
}
func result(t *testing.T, r *response, wantErr bool) map[string]any {
	t.Helper()
	if r == nil || r.Error != nil {
		t.Fatal(r)
	}
	m, ok := r.Result.(map[string]any)
	if !ok || m["isError"] != wantErr {
		t.Fatal(r)
	}
	return m
}
func TestWorkflowSessionAndRealExecution(t *testing.T) {
	s := &session{policy: granted()}
	if r := s.handle([]byte(listReq)); r.Error == nil || r.Error.Code != -32002 {
		t.Fatal(r)
	}
	s = ready(t, granted())
	b, _ := json.Marshal(s.handle([]byte(listReq)))
	if !bytes.Contains(b, []byte(`"name":"aevrix_workflow"`)) {
		t.Fatal(string(b))
	}
	args := `{"tasks":[{"id":"z","code":"emit 9;","fuel":100,"depends_on":["a","b"]},{"id":"b","code":"emit 2;","fuel":100,"depends_on":[]},` + taskJSON + `]}`
	m := result(t, s.handle([]byte(call(args))), false)
	data, _ := json.Marshal(m["structuredContent"])
	if !bytes.Contains(data, []byte(`"waves":[["a","b"],["z"]]`)) || !bytes.Contains(data, []byte(`"output":"42\n"`)) || !bytes.Contains(data, []byte(`"declared_fuel":300`)) {
		t.Fatal(string(data))
	}
}
func TestDefaultDenyAndPolicyInjection(t *testing.T) {
	p := granted()
	p.AllowEmit = false
	s := ready(t, p)
	m := result(t, s.handle([]byte(call(`{"tasks":[`+taskJSON+`]}`))), true)
	if m["structuredContent"] != nil {
		t.Fatal(m)
	}
	for _, k := range []string{`"allow_emit":true`, `"workers":4`, `"fuel":100000`} {
		r := s.handle([]byte(call(`{"tasks":[` + taskJSON + `],` + k + `}`)))
		if r == nil || r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(r)
		}
	}
}
func TestStrictArguments(t *testing.T) {
	s := ready(t, granted())
	for _, task := range []string{
		`{"id":"a","id":"b","code":"emit 1;","fuel":100,"depends_on":[]}`,
		`{"id":"a","code":"emit 1;","fuel":100,"depends_on":null}`,
		`{"id":"a","code":"emit 1;","fuel":100,"depends_on":[null]}`,
		`{"id":"a","code":"emit 1;","fuel":100}`,
		`{"id":"a","code":"emit 1;","fuel":1.5,"depends_on":[]}`,
		`{"id":"a","code":"\ud800","fuel":100,"depends_on":[]}`,
	} {
		r := s.handle([]byte(call(`{"tasks":[` + task + `]}`)))
		if r == nil || r.Error == nil {
			t.Fatal(task, r)
		}
	}
}
func TestCoreFailuresWithholdResults(t *testing.T) {
	for _, tc := range []struct {
		p workflow.Policy
		a string
	}{
		{workflow.Policy{Workers: 2, Fuel: 99, OutputBytes: 128, AllowEmit: true}, `{"tasks":[` + taskJSON + `]}`},
		{workflow.Policy{Workers: 2, Fuel: 500, OutputBytes: 1, AllowEmit: true}, `{"tasks":[` + taskJSON + `]}`},
		{granted(), `{"tasks":[` + taskJSON + `,{"id":"b","code":"assert false;","fuel":100,"depends_on":["a"]}]}`},
		{granted(), `{"tasks":[{"id":"a","code":"emit 1;","fuel":100,"depends_on":["a"]}]}`},
	} {
		s := ready(t, tc.p)
		m := result(t, s.handle([]byte(call(tc.a))), true)
		if m["structuredContent"] != nil {
			t.Fatal(m)
		}
	}
}
func TestStdioAndHostPolicy(t *testing.T) {
	var out bytes.Buffer
	in := strings.Join([]string{initReq, readyReq, listReq, call(`{"tasks":[` + taskJSON + `]}`)}, "\n") + "\n"
	if err := serve(strings.NewReader(in), &out, granted()); err != nil {
		t.Fatal(err)
	}
	lines := strings.Split(strings.TrimSpace(out.String()), "\n")
	if len(lines) != 3 {
		t.Fatal(len(lines))
	}
	for _, line := range lines {
		if !json.Valid([]byte(line)) {
			t.Fatal(line)
		}
	}
	if err := serve(strings.NewReader(in), &out, workflow.Policy{}); err == nil {
		t.Fatal("invalid policy accepted")
	}
}
