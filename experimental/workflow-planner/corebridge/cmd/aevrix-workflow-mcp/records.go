package main

import (
	"context"
	"encoding/json"
	"time"

	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	"github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge"
)

const recordTool = "aevrix_recordflow"

func recordSchema() map[string]any {
	id := map[string]any{"type": "string", "minLength": 1, "maxLength": 64, "pattern": "^[A-Za-z][A-Za-z0-9_-]*$"}
	field := map[string]any{"type": "string", "minLength": 1, "maxLength": 64, "pattern": "^[A-Za-z][A-Za-z0-9_]*$"}
	binding := map[string]any{"type": "string", "maxLength": 64, "pattern": "^input_[A-Za-z0-9_]+$"}
	obj := func(required []string, properties map[string]any) map[string]any {
		return map[string]any{"type": "object", "additionalProperties": false, "required": required, "properties": properties}
	}
	array := func(minimum, maximum int, items any) map[string]any {
		return map[string]any{"type": "array", "minItems": minimum, "maxItems": maximum, "items": items}
	}
	task := obj([]string{"id", "code", "fuel", "depends_on", "fields", "bindings"}, map[string]any{
		"id": id, "code": map[string]any{"type": "string", "minLength": 1, "maxLength": workflow.MaxProgramBytes},
		"fuel":       map[string]any{"type": "integer", "minimum": 1, "maximum": workflow.CoreMaxFuel},
		"depends_on": array(0, workflow.MaxDependencies, id),
		"fields":     array(1, corebridge.MaxRecordFields, obj([]string{"name", "type"}, map[string]any{"name": field, "type": map[string]any{"type": "string", "enum": []string{"int", "bool", "string", "ints"}}})),
		"bindings":   array(0, workflow.MaxDependencies, obj([]string{"name", "from", "field"}, map[string]any{"name": binding, "from": id, "field": field})),
	})
	return map[string]any{"name": recordTool, "description": "Execute bounded AEVRIX programs with named typed output fields in emit order and native direct-dependency field bindings. Host permissions and budgets apply. Flat records only.", "inputSchema": obj([]string{"tasks"}, map[string]any{"tasks": array(1, workflow.MaxTasks, task)})}
}

func recordString(raw json.RawMessage) (string, bool) {
	var s string
	ok := json.Unmarshal(raw, &s) == nil && len(s) > 0 && len(s) <= 64
	return s, ok
}

func decodeRecords(raw json.RawMessage) ([]corebridge.RecordProgram, bool) {
	p, ok := object(raw, "name", "arguments", "_meta")
	name, valid := recordString(p["name"])
	if !ok || !valid || name != recordTool {
		return nil, false
	}
	a, ok := object(p["arguments"], "tasks")
	var rows []json.RawMessage
	if !ok || json.Unmarshal(a["tasks"], &rows) != nil || len(rows) == 0 || len(rows) > workflow.MaxTasks {
		return nil, false
	}
	out := make([]corebridge.RecordProgram, len(rows))
	plain := make([]map[string]json.RawMessage, len(rows))
	for i, row := range rows {
		m, ok := object(row, "id", "code", "fuel", "depends_on", "fields", "bindings")
		var fs, bs []json.RawMessage
		if !ok || len(m) != 6 || json.Unmarshal(m["fields"], &fs) != nil || len(fs) == 0 || len(fs) > corebridge.MaxRecordFields || json.Unmarshal(m["bindings"], &bs) != nil || bs == nil || len(bs) > workflow.MaxDependencies {
			return nil, false
		}
		for _, f := range fs {
			v, ok := object(f, "name", "type")
			n, nok := recordString(v["name"])
			typ, tok := recordString(v["type"])
			if !ok || len(v) != 2 || !nok || !tok || (typ != "int" && typ != "bool" && typ != "string" && typ != "ints") {
				return nil, false
			}
			out[i].Fields = append(out[i].Fields, corebridge.Field{Name: n, Type: typ})
		}
		for _, b := range bs {
			v, ok := object(b, "name", "from", "field")
			n, nok := recordString(v["name"])
			from, fok := recordString(v["from"])
			field, fiok := recordString(v["field"])
			if !ok || len(v) != 3 || !nok || !fok || !fiok {
				return nil, false
			}
			out[i].Bindings = append(out[i].Bindings, corebridge.FieldBinding{Name: n, From: from, Field: field})
		}
		delete(m, "fields")
		delete(m, "bindings")
		plain[i] = m
	}
	converted, err := json.Marshal(map[string]any{"name": toolName, "arguments": map[string]any{"tasks": plain}})
	if err != nil {
		return nil, false
	}
	programs, ok := decodePrograms(converted)
	if !ok {
		return nil, false
	}
	for i, p := range programs {
		out[i].Program = p
	}
	return out, true
}

func (s *session) callRecords(q request) *response {
	r := &response{JSONRPC: "2.0", ID: q.ID}
	ps, valid := decodeRecords(q.Params)
	if !valid {
		r.Error = &rpcError{-32602, "Invalid record workflow arguments"}
		return r
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	x, err := corebridge.ExecuteRecords(s.dispatchContext(ctx), ps, s.policyForBoundCall())
	if err != nil {
		r.Result = map[string]any{"content": []any{map[string]any{"type": "text", "text": "Record workflow rejected or execution failed"}}, "isError": true}
		return r
	}
	data := map[string]any{"waves": x.Plan.Waves, "declared_fuel": x.Plan.TotalFuel, "records": x.Records}
	b, err := json.Marshal(data)
	if err != nil {
		r.Error = &rpcError{-32603, "Internal error"}
		return r
	}
	r.Result = map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "structuredContent": data, "isError": false}
	return r
}
