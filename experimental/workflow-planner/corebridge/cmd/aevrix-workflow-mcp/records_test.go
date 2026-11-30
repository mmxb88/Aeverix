package main

import (
	"encoding/json"
	"strings"
	"testing"
)

const recordArgs = `{"tasks":[{"id":"invoice","code":"emit 6; emit 7; emit \"é; emit 999;\"; emit ints(6,7,9007199254740993);","fuel":100,"depends_on":[],"fields":[{"name":"units","type":"int"},{"name":"price","type":"int"},{"name":"note","type":"string"},{"name":"items","type":"ints"}],"bindings":[]},{"id":"total","code":"emit input_units * input_price; emit input_note; emit at(input_items,2);","fuel":100,"depends_on":["invoice"],"fields":[{"name":"amount","type":"int"},{"name":"note","type":"string"},{"name":"exact","type":"int"}],"bindings":[{"name":"input_units","from":"invoice","field":"units"},{"name":"input_price","from":"invoice","field":"price"},{"name":"input_note","from":"invoice","field":"note"},{"name":"input_items","from":"invoice","field":"items"}]}]}`

func recordCall(a string) string {
	return strings.Replace(call(a), `"aevrix_workflow"`, `"aevrix_recordflow"`, 1)
}

func TestRecordsMCPReal(t *testing.T) {
	s := ready(t, granted())
	m := result(t, s.handle([]byte(recordCall(recordArgs))), false)
	b, _ := json.Marshal(m["structuredContent"])
	for _, want := range []string{`"amount":{"type":"int","int":"42"}`, `"note":{"type":"string","string":"é; emit 999;"}`, `"exact":{"type":"int","int":"9007199254740993"}`, `"waves":[["invoice"],["total"]]`} {
		if !strings.Contains(string(b), want) {
			t.Fatal(string(b))
		}
	}
	b, _ = json.Marshal(s.handle([]byte(listReq)))
	for _, name := range []string{toolName, dataTool, typedTool, recordTool} {
		if !strings.Contains(string(b), `"name":"`+name+`"`) {
			t.Fatal(string(b))
		}
	}
}

func TestRecordsMCPStrictArguments(t *testing.T) {
	s := ready(t, granted())
	for _, a := range []string{
		strings.Replace(recordArgs, `"fields":[`, `"extra":1,"fields":[`, 1),
		strings.Replace(recordArgs, `"bindings":[]`, `"bindings":null`, 1),
		strings.Replace(recordArgs, `"name":"units"`, `"name":null`, 1),
		strings.Replace(recordArgs, `"type":"int"`, `"type":"object"`, 1),
		strings.Replace(recordArgs, `"field":"units"`, `"field":"units","extra":1`, 1),
		strings.Replace(recordArgs, `"field":"units"`, `"field":"units","field":"price"`, 1),
		strings.Replace(recordArgs, `"tasks":`, `"allow_emit":true,"tasks":`, 1),
		strings.Replace(recordArgs, `"fuel":100`, `"fuel":1.5`, 1),
	} {
		r := s.handle([]byte(recordCall(a)))
		if r == nil || r.Error == nil || (r.Error.Code != -32602 && r.Error.Code != -32600) {
			t.Fatal(a, r)
		}
	}
}

func TestRecordsMCPNoPartialResults(t *testing.T) {
	for _, a := range []string{
		strings.Replace(recordArgs, `"field":"units"`, `"field":"missing"`, 1),
		strings.Replace(recordArgs, `"name":"price"`, `"name":"units"`, 1),
		strings.Replace(recordArgs, `emit 6; emit 7;`, `emit 6;`, 1),
		strings.Replace(recordArgs, `emit input_units * input_price;`, `assert false;`, 1),
	} {
		s := ready(t, granted())
		m := result(t, s.handle([]byte(recordCall(a))), true)
		if m["structuredContent"] != nil {
			t.Fatal(m)
		}
	}
}

func TestRecordsMCPHostPolicy(t *testing.T) {
	for _, mode := range []string{"emit", "fuel", "output"} {
		p := granted()
		switch mode {
		case "emit":
			p.AllowEmit = false
		case "fuel":
			p.Fuel = 199
		case "output":
			p.OutputBytes = 1
		}
		s := ready(t, p)
		if m := result(t, s.handle([]byte(recordCall(recordArgs))), true); m["structuredContent"] != nil {
			t.Fatal(mode, m)
		}
	}
}
