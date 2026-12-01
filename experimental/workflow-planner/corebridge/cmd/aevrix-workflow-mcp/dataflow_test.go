package main

import (
	"encoding/json"
	"strings"
	"testing"
)

const dataArgs = `{"tasks":[{"id":"a","code":"emit 6;","fuel":100,"depends_on":[],"output_type":"int","bindings":[]},{"id":"b","code":"emit input_a * 7;","fuel":100,"depends_on":["a"],"output_type":"int","bindings":[{"name":"input_a","from":"a"}]}]}`

func dataCall(a string) string {
	return strings.Replace(call(a), `"aevrix_workflow"`, `"aevrix_dataflow"`, 1)
}
func TestDataflowMCPReal(t *testing.T) {
	s := ready(t, granted())
	m := result(t, s.handle([]byte(dataCall(dataArgs))), false)
	b, _ := json.Marshal(m["structuredContent"])
	if !strings.Contains(string(b), `"b":{"type":"int","value":"42"}`) {
		t.Fatal(string(b))
	}
	l, _ := json.Marshal(s.handle([]byte(listReq)))
	if !strings.Contains(string(l), `"name":"aevrix_dataflow"`) {
		t.Fatal(string(l))
	}
}
func TestDataflowMCPStrictAndDenied(t *testing.T) {
	s := ready(t, granted())
	for _, a := range []string{strings.Replace(dataArgs, `"bindings":[]`, `"bindings":null`, 1), strings.Replace(dataArgs, `"from":"a"`, `"from":"a","extra":1`, 1), strings.Replace(dataArgs, `"output_type":"int"`, `"output_type":"string"`, 1), strings.Replace(dataArgs, `"tasks":`, `"allow_emit":true,"tasks":`, 1)} {
		r := s.handle([]byte(dataCall(a)))
		if r == nil || r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(a, r)
		}
	}
	p := granted()
	p.AllowEmit = false
	s = ready(t, p)
	m := result(t, s.handle([]byte(dataCall(dataArgs))), true)
	if m["structuredContent"] != nil {
		t.Fatal(m)
	}
}
