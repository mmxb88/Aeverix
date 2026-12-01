package main

import (
	"context"
	"encoding/json"
	workflow "github.com/mmxb88/Aeverix/experimental/workflow-planner"
	"github.com/mmxb88/Aeverix/experimental/workflow-planner/corebridge"
	"time"
)

const dataTool = "aevrix_dataflow"
const typedTool = "aevrix_typedflow"

func dataSchema() map[string]any {
	return flowSchema(dataTool, "Bounded typed dataflow; each task emits exactly one int or bool; direct dependency bindings only; permissions are host-controlled.", []string{"int", "bool"})
}
func typedSchema() map[string]any {
	return flowSchema(typedTool, "Experimental native typed workflow; each task emits exactly one int, bool, UTF-8 string or list of ints; direct dependency bindings only; permissions are host-controlled.", []string{"int", "bool", "string", "ints"})
}
func flowSchema(name, description string, types []string) map[string]any {
	return map[string]any{"name": name, "description": description, "inputSchema": map[string]any{"type": "object", "additionalProperties": false, "required": []string{"tasks"}, "properties": map[string]any{"tasks": map[string]any{"type": "array", "minItems": 1, "maxItems": workflow.MaxTasks, "items": map[string]any{"type": "object", "additionalProperties": false, "required": []string{"id", "code", "fuel", "depends_on", "output_type", "bindings"}, "properties": map[string]any{
		"id": map[string]any{"type": "string", "minLength": 1, "maxLength": 64}, "code": map[string]any{"type": "string", "minLength": 1, "maxLength": workflow.MaxProgramBytes}, "fuel": map[string]any{"type": "integer", "minimum": 1, "maximum": workflow.CoreMaxFuel}, "depends_on": map[string]any{"type": "array", "maxItems": workflow.MaxDependencies, "items": map[string]any{"type": "string"}}, "output_type": map[string]any{"type": "string", "enum": types}, "bindings": map[string]any{"type": "array", "maxItems": workflow.MaxDependencies, "items": map[string]any{"type": "object", "additionalProperties": false, "required": []string{"name", "from"}, "properties": map[string]any{"name": map[string]any{"type": "string", "pattern": "^input_[A-Za-z0-9_]+$", "maxLength": 64}, "from": map[string]any{"type": "string", "maxLength": 64}}}},
	}}}}}}
}
func decodeData(raw json.RawMessage) ([]corebridge.DataProgram, bool) {
	return decodeFlow(raw, dataTool)
}
func decodeFlow(raw json.RawMessage, tool string) ([]corebridge.DataProgram, bool) {
	p, ok := object(raw, "name", "arguments", "_meta")
	var name string
	if !ok || json.Unmarshal(p["name"], &name) != nil || name != tool {
		return nil, false
	}
	a, ok := object(p["arguments"], "tasks")
	var rows []json.RawMessage
	if !ok || json.Unmarshal(a["tasks"], &rows) != nil || len(rows) == 0 || len(rows) > workflow.MaxTasks {
		return nil, false
	}
	out := make([]corebridge.DataProgram, len(rows))
	plain := make([]map[string]json.RawMessage, len(rows))
	for i, row := range rows {
		m, ok := object(row, "id", "code", "fuel", "depends_on", "output_type", "bindings")
		var typ string
		var bs []json.RawMessage
		if !ok || len(m) != 6 || json.Unmarshal(m["output_type"], &typ) != nil || (typ != "int" && typ != "bool" && !(tool == typedTool && (typ == "string" || typ == "ints"))) || json.Unmarshal(m["bindings"], &bs) != nil || bs == nil || len(bs) > workflow.MaxDependencies {
			return nil, false
		}
		out[i].OutputType = typ
		for _, v := range bs {
			b, ok := object(v, "name", "from")
			var n, f string
			if !ok || len(b) != 2 || json.Unmarshal(b["name"], &n) != nil || json.Unmarshal(b["from"], &f) != nil || len(n) == 0 || len(n) > 64 || len(f) == 0 || len(f) > 64 {
				return nil, false
			}
			out[i].Bindings = append(out[i].Bindings, corebridge.Binding{Name: n, From: f})
		}
		delete(m, "output_type")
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
func (s *session) callData(q request) *response {
	r := &response{JSONRPC: "2.0", ID: q.ID}
	ps, valid := decodeData(q.Params)
	if !valid {
		r.Error = &rpcError{-32602, "Invalid dataflow arguments"}
		return r
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	x, err := corebridge.ExecuteData(s.dispatchContext(ctx), ps, s.policyForCall())
	if err != nil {
		r.Result = map[string]any{"content": []any{map[string]any{"type": "text", "text": "Dataflow rejected or execution failed"}}, "isError": true}
		return r
	}
	data := map[string]any{"waves": x.Plan.Waves, "declared_fuel": x.Plan.TotalFuel, "values": x.Values}
	b, err := json.Marshal(data)
	if err != nil {
		r.Error = &rpcError{-32603, "Internal error"}
		return r
	}
	r.Result = map[string]any{"content": []any{map[string]any{"type": "text", "text": string(b)}}, "structuredContent": data, "isError": false}
	return r
}
