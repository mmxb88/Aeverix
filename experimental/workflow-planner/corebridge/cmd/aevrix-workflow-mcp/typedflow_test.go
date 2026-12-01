package main

import (
	"encoding/json"
	"strings"
	"testing"
)

const typedArgs = `{"tasks":[{"id":"a","code":"emit ints(6,7,9007199254740993);","fuel":100,"depends_on":[],"output_type":"ints","bindings":[]},{"id":"b","code":"emit at(input_a,0)*at(input_a,1);","fuel":100,"depends_on":["a"],"output_type":"int","bindings":[{"name":"input_a","from":"a"}]},{"id":"text","code":"emit \"é; emit 999;\";","fuel":100,"depends_on":[],"output_type":"string","bindings":[]},{"id":"copy","code":"emit input_text;","fuel":100,"depends_on":["text"],"output_type":"string","bindings":[{"name":"input_text","from":"text"}]}]}`

func typedCall(a string) string {
	return strings.Replace(call(a), `"aevrix_workflow"`, `"aevrix_typedflow"`, 1)
}
func TestTypedMCPReal(t *testing.T) {
	s := ready(t, granted())
	m := result(t, s.handle([]byte(typedCall(typedArgs))), false)
	b, _ := json.Marshal(m["structuredContent"])
	for _, want := range []string{`"b":{"type":"int","int":"42"}`, `"copy":{"type":"string","string":"é; emit 999;"}`, `"ints":["6","7","9007199254740993"]`} {
		if !strings.Contains(string(b), want) {
			t.Fatal(string(b))
		}
	}
	l, _ := json.Marshal(s.handle([]byte(listReq)))
	if !strings.Contains(string(l), `"name":"aevrix_typedflow"`) {
		t.Fatal(string(l))
	}
}
func TestTypedMCPDenialsAndLegacy(t *testing.T) {
	s := ready(t, granted())
	for _, a := range []string{strings.Replace(typedArgs, `"bindings":[]`, `"bindings":null`, 1), strings.Replace(typedArgs, `"tasks":`, `"allow_emit":true,"tasks":`, 1), strings.Replace(typedArgs, `"output_type":"ints"`, `"output_type":"bytes"`, 1)} {
		r := s.handle([]byte(typedCall(a)))
		if r == nil || r.Error == nil || r.Error.Code != -32602 {
			t.Fatal(a, r)
		}
	}
	if r := s.handle([]byte(dataCall(typedArgs))); r.Error == nil || r.Error.Code != -32602 {
		t.Fatal(r)
	}
	p := granted()
	p.AllowEmit = false
	s = ready(t, p)
	if m := result(t, s.handle([]byte(typedCall(typedArgs))), true); m["structuredContent"] != nil {
		t.Fatal(m)
	}
}
